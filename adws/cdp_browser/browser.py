"""CdpWorkflowBrowser: IBrowserAdapter spoken over the DevTools protocol.

One page channel (the tab being driven) and, opened only when downloads are
configured, one browser channel -- kept open until release, because Chrome
forgets a download folder when the session that set it goes away.

Beyond IBrowserAdapter it offers the things a person steering by conversation
needs: `go_back`, `open_tab`, `target_id`, and `form_controls` -- the page's
operable controls, so a caller chooses a selector instead of guessing one.
"""
from __future__ import annotations

import json
import time
from typing import Any

from browser_session.models import DebugEndpoint, TabInfo
from browser_workflows.errors import BrowserWorkflowError
from browser_workflows.interfaces.browser import IWorkflowElement
from browser_workflows.models import ElementSummary
from browser_workflows.playback.selenium_browser import INTERACTIVE_JS

from .channel import CdpCommandError
from .element import GROUP, CdpElement
from .forms import FORM_CONTROLS_JS
from .highlights import HIGHLIGHTS_JS, TEXT_DIGEST_JS
from .interfaces import CdpTarget, ICdpChannel, ICdpConnector, ITargetDirectory
from .targets import pinned

#: key -> ( code, windowsVirtualKeyCode, text typed by it )
KEYS: dict[ str, tuple[ str, int, str ]] = {
    "Enter":     ( "Enter",     13, "\r" ),
    "Tab":       ( "Tab",        9, "" ),
    "Escape":    ( "Escape",    27, "" ),
    "Backspace": ( "Backspace",  8, "" ),
    "ArrowDown": ( "ArrowDown", 40, "" ),
    "ArrowUp":   ( "ArrowUp",   38, "" ),
    "Space":     ( "Space",     32, " " ),
    " ":         ( "Space",     32, " " ),
}

#: Chrome's answer while a new document's JavaScript context does not exist yet.
_NO_CONTEXT = "Cannot find default execution context"

#: The flag `_mark` leaves on a document about to be navigated away from.
_MARK = "__cdpWorkflowLeaving"

#: `find` searches the page *and* its same-origin frames, deepest last. Accela puts the attachment
#: list -- the `.tif` a person clicks -- inside `iframeAttachmentList`, so a selector matched against
#: `document` alone answered "none" for an element that is plainly on the screen. A cross-origin frame
#: has no contentDocument and is skipped; a bad selector still finds nothing, as before.
_FIND = """(() => {
  const hits = [];
  const visit = (doc, depth) => {
    try { hits.push(...doc.querySelectorAll(%s)); } catch (e) {}
    if (depth >= 5) return;
    for (const frame of doc.querySelectorAll("iframe,frame")) {
      let inner = null;
      try { inner = frame.contentDocument; } catch (e) { inner = null; }
      if (inner) visit(inner, depth + 1);
    }
  };
  visit(document, 0);
  return hits;
})()"""

#: `body_text` reads the page and its same-origin frames for the same reason `find` does: the text a
#: person is looking at includes what the frames are showing. Each frame's text is introduced by its
#: id or name, so a caller can tell where a line came from. Cross-origin frames contribute nothing.
_BODY_TEXT = """(() => {
  const parts = [];
  const visit = (doc, depth, label) => {
    const body = doc.body;
    if (body && body.innerText.trim()) parts.push(label ? "[frame " + label + "]\\n" + body.innerText : body.innerText);
    if (depth >= 5) return;
    for (const frame of doc.querySelectorAll("iframe,frame")) {
      let inner = null;
      try { inner = frame.contentDocument; } catch (e) { inner = null; }
      if (inner) visit(inner, depth + 1, frame.id || frame.name || frame.src.slice(0, 60));
    }
  };
  visit(document, 0, "");
  return parts.join("\\n\\n");
})()"""

_SELECT = """function (wanted) {
  const options = Array.from(this.options || []);
  const hit = options.find(o => o.value === wanted) || options.find(o => o.text.trim() === wanted);
  if (!hit) return false;
  this.value = hit.value;
  this.dispatchEvent(new Event('input', { bubbles: true }));
  this.dispatchEvent(new Event('change', { bubbles: true }));
  return true;
}"""


#: A same-origin anchor with `download` set saves the file the viewer is showing, as the tab's own
#: request (its cookies, its sign-in). Only when the document is not a web page.
_SAVE_SHOWN = """(() => {
  if (/^(text\\/html|application\\/xhtml)/.test(document.contentType || 'text/html')) return false;
  const a = document.createElement('a');
  a.href = location.href; a.download = '';
  (document.body || document.documentElement).appendChild(a); a.click(); a.remove();
  return true;
})()"""

#: True only when exactly one password field is drawn and Chrome marks it autofilled. Reads no value.
_AUTOFILLED_JS = """(() => {
  const filled = e => { try { return e.matches(':-webkit-autofill') || e.matches(':autofill'); } catch (x) { return false; } };
  const shown = [...document.querySelectorAll('input[type=password]')].filter(e => {
    const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
  return shown.length === 1 && filled(shown[0]);
})()"""


#: The document.readyState values that count as having reached a wanted state.
_AT_LEAST = { "complete": ( "complete", ), "interactive": ( "interactive", "complete" )}


class CdpWorkflowBrowser:
    def __init__( self, endpoint: DebugEndpoint, target: CdpTarget,
                  directory: ITargetDirectory, connector: ICdpConnector,
                  load_timeout_seconds: float = 30.0, answer_seconds: float = 30.0 ) -> None:
        """`answer_seconds`: how long the starting tab gets to answer. CdpNoAnswer if it doesn't."""
        self._endpoint  = endpoint
        self._directory = directory
        self._connector = connector
        self._timeout   = load_timeout_seconds
        self._target    = target
        self._page      = self._open( target, answer_seconds )
        self._browser: ICdpChannel | None = None

    # -- extras -------------------------------------------------------------------

    @property
    def target_id( self ) -> str:
        return self._target.id

    def go_back( self ) -> None:
        self._mark()
        self._evaluate( "history.back()" )
        self._wait_replaced( allow_same_document=True )

    def open_tab( self, url: str ) -> None:
        self._switch( self._directory.open_page( self._endpoint, url ))
        self._directory.activate( self._endpoint, self._target.id )
        self._wait_loaded()

    # -- IElementQuery ------------------------------------------------------------

    def find( self, css_selector: str ) -> list[ IWorkflowElement ]:
        result = self._page.call( "Runtime.evaluate", {
            "expression":  _FIND % json.dumps( css_selector ),
            "objectGroup": GROUP,
        })
        if "exceptionDetails" in result:
            return []                                   # an invalid selector finds nothing
        array_id = result.get( "result", {}).get( "objectId" )
        if not array_id:
            return []
        props = self._page.call( "Runtime.getProperties", { "objectId": array_id, "ownProperties": True })
        found = [ p for p in props.get( "result", []) if p.get( "name", "" ).isdigit()
                  and p.get( "value", {}).get( "objectId" )]
        found.sort( key=lambda p: int( p[ "name" ]))
        return [ CdpElement( self._page, p[ "value" ][ "objectId" ]) for p in found ]

    # -- IPageState ---------------------------------------------------------------

    @property
    def current_url( self ) -> str:
        return str( self._evaluate( "location.href" ) or "" )

    @property
    def title( self ) -> str:
        return str( self._evaluate( "document.title" ) or "" )

    def ready_state( self ) -> str:
        try:
            return str( self._evaluate( "document.readyState" ) or "" )
        except BrowserWorkflowError:
            return "loading"                            # the document was mid-replacement

    def body_text( self ) -> str:
        return str( self._evaluate( _BODY_TEXT ) or "" )

    # -- IPageNavigator -----------------------------------------------------------

    def navigate( self, url: str ) -> None:
        self._mark()
        result = self._page.call( "Page.navigate", { "url": url })
        if result.get( "errorText" ):
            raise BrowserWorkflowError( f"could not open { url }: { result[ 'errorText' ]}" )
        # No loaderId means a same-document move (a #fragment): nothing is replaced.
        self._wait_replaced( allow_same_document=not result.get( "loaderId" ))

    def reload( self, ready: str = "complete" ) -> None:
        """Reload the tab as it stands (Page.reload), and wait for the new document to reach `ready`.
        "interactive" is the page's own document parsed, without waiting for every image and iframe:
        a caller that then waits for its own element should ask for that, because a page that embeds
        other pages (the dashboard does) can take far longer than the load timeout to finish them in a
        hidden tab."""
        self._mark()
        self._page.call( "Page.reload", { "ignoreCache": False })
        self._wait_replaced( allow_same_document=False, ready=ready )

    def is_foreground( self ) -> bool:
        """Does the page itself say it is the visible tab? (document.visibilityState)"""
        return self._evaluate( "document.visibilityState" ) == "visible"

    def sign_in_autofilled( self ) -> bool:
        """Has Chrome's password manager filled the page's one visible password field? A yes or no and nothing
        more: no value is read (until a person touches the page Chrome hides an autofilled value from scripts
        anyway), and two password fields, or none, is a no."""
        try:
            return self._evaluate( _AUTOFILLED_JS ) is True
        except ( BrowserWorkflowError, CdpCommandError ):
            return False

    def capture_png( self, path: str ) -> bool:
        """Page.captureScreenshot of the visible page into `path`. False if the browser gave no image.
        (`screenshot` stays False on purpose: Cashy reads the DOM and the playback engine relies on that.)"""
        import base64
        data = self._page.call( "Page.captureScreenshot", { "format": "png" }).get( "data" )
        if not data:
            return False
        with open( path, "wb" ) as handle:
            handle.write( base64.b64decode( data ))
        return True

    def capture_image( self, path: str, image_format: str = "jpeg", full_page: bool = True ) -> bool:
        """A picture of the whole page (beyond the window when `full_page`) into `path`, as evidence of what it
        showed. Additive like `capture_png`; `screenshot` stays False. Best effort: False, never an exception --
        and when the whole-page capture is refused, the visible part is tried before giving up."""
        import base64
        params: dict[ str, Any ] = { "format": image_format }
        if image_format == "jpeg":
            params[ "quality" ] = 85
        attempts = [ { **params, "captureBeyondViewport": True }, params ] if full_page else [ params ]
        for attempt in attempts:
            try:
                data = self._page.call( "Page.captureScreenshot", attempt, timeout_seconds=20.0 ).get( "data" )
            except ( BrowserWorkflowError, CdpCommandError ):
                continue
            if data:
                try:
                    with open( path, "wb" ) as handle:
                        handle.write( base64.b64decode( data ))
                except ( OSError, ValueError ):
                    return False
                return True
        return False

    # -- IFormControls ------------------------------------------------------------

    def select_option( self, element: IWorkflowElement, value: str ) -> None:
        if not isinstance( element, CdpElement ):
            raise BrowserWorkflowError( "select_option needs an element this browser found" )
        chosen = self._page.call( "Runtime.callFunctionOn", {
            "objectId": element.object_id, "functionDeclaration": _SELECT,
            "arguments": [{ "value": value }], "returnByValue": True,
        }).get( "result", {}).get( "value" )
        if not chosen:
            raise BrowserWorkflowError( f"the list has no option { value!r}" )

    def press_key( self, element: IWorkflowElement | None, key: str ) -> None:
        if key not in KEYS:
            raise BrowserWorkflowError( f"unsupported key { key!r}; supported: { ', '.join( sorted( KEYS ))}" )
        if isinstance( element, CdpElement ):
            element.focus()
        code, vk, typed = KEYS[ key ]
        name = "Enter" if code == "Enter" else ( " " if code == "Space" else key )
        down: dict[ str, Any ] = { "type": "keyDown" if typed else "rawKeyDown", "key": name, "code": code,
                                   "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk }
        if typed:
            down[ "text" ] = typed
        self._page.call( "Input.dispatchKeyEvent", down )
        self._page.call( "Input.dispatchKeyEvent", { "type": "keyUp", "key": name, "code": code,
                                                     "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk })

    # -- IPageInspector -----------------------------------------------------------

    def screenshot( self, path: str ) -> bool:
        """Never: this browser reads the DOM, it does not take pictures."""
        return False

    def interactive_elements( self, limit: int = 60 ) -> list[ ElementSummary ]:
        rows = self._evaluate( f"(function () {{ { INTERACTIVE_JS } }})({ int( limit ) })" ) or []
        return [ ElementSummary.model_validate( r ) for r in rows ]

    def form_controls( self, limit: int = 60 ) -> dict[ str, Any ]:
        """What this page offers a person to operate: every input, dropdown (with its options and
        the one chosen now), checkbox and button, each with a stable selector and whether it can be
        operated. `{ "total": n, "controls": [ ... ] }`; hidden inputs are left out and no field's
        typed text is ever read. Additive, like `reload` and `capture_png`: reading the controls is
        what stops a caller guessing a selector."""
        found = self._evaluate( FORM_CONTROLS_JS.replace( "LIMIT", str( int( limit ))))
        return found if isinstance( found, dict ) else { "total": 0, "controls": []}

    def highlights( self, root_css: str = "", limit: int = 40, sample_ms: int = 1500 ) -> dict[ str, Any ]:
        """Every highlighted element under `root_css` (the body when empty): its text, classes,
        computed style, running animations with their keyframes, and its background sampled every
        100 ms for `sample_ms`. `{ "root_found": bool, "items": [ ... ] }`. Additive, like
        `form_controls`: it is what lets a caller see *which* line blinks without being told."""
        script = ( HIGHLIGHTS_JS.replace( "ROOT", json.dumps( root_css or "" ))
                   .replace( "LIMIT", str( int( limit ))).replace( "SAMPLE_MS", str( int( sample_ms ))))
        found = self._evaluate_async( script, timeout_seconds=10.0 + sample_ms / 1000.0 )
        return found if isinstance( found, dict ) else { "root_found": False, "items": []}

    def text_digest( self, css: str ) -> dict[ str, Any ]:
        """The sha256 and length of a field's value, hashed in the page; the text itself never leaves it."""
        found = self._evaluate_async( TEXT_DIGEST_JS.replace( "CSS_SELECTOR", json.dumps( css )))
        return found if isinstance( found, dict ) else { "found": False }

    # -- ITabs --------------------------------------------------------------------

    def tabs( self ) -> list[ TabInfo ]:
        return [ TabInfo( handle=t.id, url=t.url ) for t in self._directory.pages( self._endpoint )]

    def focus( self, handle: str ) -> None:
        if handle == self._target.id:
            return
        match = [ t for t in self._directory.pages( self._endpoint ) if t.id == handle ]
        if not match:
            raise BrowserWorkflowError( f"no open tab { handle }" )
        self._switch( match[ 0 ])
        self._directory.activate( self._endpoint, handle )

    # -- window -------------------------------------------------------------------

    def bring_to_front( self, pause_seconds: float = 0.4 ) -> bool:
        """Put this tab's window on top of every other window on the desktop, so a person can act in it.

        Windows won't let a background program take the foreground (SetForegroundWindow from PowerShell is
        refused, and Defender blocks the usual workaround), but Chrome restoring its own minimized window is
        allowed to raise it -- so: activate the tab, minimize its window, put it back the way it was
        (maximized stays maximized). Verified on R46, 2026-11-27. Best effort: False, never an exception."""
        try:
            self._page.call( "Page.bringToFront" )
            browser = self._browser_channel()
            window = browser.call( "Browser.getWindowForTarget", { "targetId": self._target.id })
            window_id, state = window[ "windowId" ], window.get( "bounds", {}).get( "windowState", "normal" )
            if state == "fullscreen":
                return True                             # already covering the screen; leave it
            back = state if state == "maximized" else "normal"
            browser.call( "Browser.setWindowBounds", { "windowId": window_id, "bounds": { "windowState": "minimized" }})
            time.sleep( pause_seconds )
            browser.call( "Browser.setWindowBounds", { "windowId": window_id, "bounds": { "windowState": back }})
            return True
        except ( BrowserWorkflowError, CdpCommandError, KeyError, TypeError ):
            return False

    # -- IDownloadSettings --------------------------------------------------------

    def _browser_channel( self ) -> ICdpChannel:
        if self._browser is None:
            self._browser = self._connector.connect( self._directory.browser_socket( self._endpoint ))
        return self._browser

    def configure_downloads( self, directory: str ) -> None:
        try:
            self._browser_channel().call( "Browser.setDownloadBehavior",
                                { "behavior": "allow", "downloadPath": directory, "eventsEnabled": True })
        except CdpCommandError as exc:
            raise BrowserWorkflowError( f"cannot configure downloads to { directory }: { exc }" ) from exc

    def save_shown_file( self ) -> bool:
        """The tab shows a file, not a page (a PDF in Chrome's viewer): save it, with the tab's own
        cookies, into wherever downloads are set to go. An HTML page is left alone and answers False."""
        return bool( self._evaluate( _SAVE_SHOWN ))

    # -- release ------------------------------------------------------------------

    def release( self ) -> None:
        """Close the sockets. The tabs and the browser stay exactly as they are."""
        for channel in ( self._page, self._browser ):
            if channel is None:
                continue
            try:
                if channel is self._page:
                    channel.call( "Runtime.releaseObjectGroup", { "objectGroup": GROUP }, timeout_seconds=2.0 )
            except BrowserWorkflowError:
                pass
            finally:
                channel.close()
        self._browser = None

    # -- plumbing -----------------------------------------------------------------

    def _open( self, target: CdpTarget, answer_seconds: float = 30.0 ) -> ICdpChannel:
        if not target.webSocketDebuggerUrl:
            raise BrowserWorkflowError( f"tab { target.id } is already being debugged by another client" )
        channel = self._connector.connect( pinned( target.webSocketDebuggerUrl, self._endpoint ))
        try:
            channel.call( "Page.enable", timeout_seconds=answer_seconds )
        except BrowserWorkflowError:
            channel.close()
            raise
        return channel

    def _switch( self, target: CdpTarget ) -> None:
        old = self._page
        self._page, self._target = self._open( target ), target
        try:
            old.call( "Runtime.releaseObjectGroup", { "objectGroup": GROUP }, timeout_seconds=2.0 )
        except BrowserWorkflowError:
            pass
        old.close()

    def _evaluate( self, expression: str ) -> Any:
        result = self._settled_call({ "expression": expression, "returnByValue": True })
        if "exceptionDetails" in result:
            details = result[ "exceptionDetails" ]
            raise BrowserWorkflowError( str( details.get( "exception", {}).get( "description" )
                                             or details.get( "text", "script error" ))[ :200 ])
        return result.get( "result", {}).get( "value" )

    def _settled_call( self, params: dict[ str, Any ], seconds: float = 5.0 ) -> dict[ str, Any ]:
        """Runtime.evaluate, waiting out a document that has no JavaScript context yet. A tab the debug
        Chrome has only just opened answers "Cannot find default execution context" for a moment
        (2026-11-11, R46: Cashy's first read of the launcher's start tab failed on it)."""
        deadline = time.monotonic() + seconds
        while True:
            try:
                return self._page.call( "Runtime.evaluate", params )
            except CdpCommandError as exc:
                if _NO_CONTEXT not in str( exc ) or time.monotonic() >= deadline:
                    raise
            time.sleep( 0.2 )

    def _evaluate_async( self, expression: str, timeout_seconds: float = 30.0 ) -> Any:
        result = self._page.call( "Runtime.evaluate", { "expression": expression, "returnByValue": True,
                                                         "awaitPromise": True }, timeout_seconds=timeout_seconds )
        if "exceptionDetails" in result:
            details = result[ "exceptionDetails" ]
            raise BrowserWorkflowError( str( details.get( "exception", {}).get( "description" )
                                             or details.get( "text", "script error" ))[ :200 ])
        return result.get( "result", {}).get( "value" )

    def _wait_loaded( self ) -> None:
        deadline = time.monotonic() + self._timeout
        time.sleep( 0.1 )
        while time.monotonic() < deadline:
            if self.ready_state() == "complete":
                return
            time.sleep( 0.2 )
        raise BrowserWorkflowError( f"the page did not finish loading within { round( self._timeout ) }s" )

    def _mark( self ) -> None:
        """Tag the current document, so a wait can tell when it has been replaced
        (until then the old one still reports readyState "complete")."""
        try:
            self._evaluate( f"window.{ _MARK } = true" )
        except BrowserWorkflowError:
            pass

    def _wait_replaced( self, allow_same_document: bool, ready: str = "complete" ) -> None:
        """Until a new, fully loaded document is in the tab. A move that may stay
        in the same document (history.back() to a #fragment) is accepted once
        the page has been complete for a second without being replaced."""
        start    = time.monotonic()
        deadline = start + self._timeout
        while time.monotonic() < deadline:
            time.sleep( 0.1 )
            try:
                replaced = not self._evaluate( f"!!window.{ _MARK }" )
            except BrowserWorkflowError:
                continue                                # mid-replacement
            settled_in_place = allow_same_document and time.monotonic() - start > 1.0
            if ( replaced or settled_in_place ) and self.ready_state() in _AT_LEAST[ ready ]:
                return
        raise BrowserWorkflowError( f"the page did not finish loading within { round( self._timeout ) }s" )
