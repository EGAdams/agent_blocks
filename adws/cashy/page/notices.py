"""AcknowledgeOnlyNoticeDismisser: INoticeDismisser.

Fifth Third can greet a sign-in with "Attention: Well, that didn't go as planned..." and a single OK, laid over
the top accounts (2026-12-01; the first sign-in picture caught it). Pressing OK only closes the box. This closes
such a box before Cashy keeps her picture, and nothing else:

- the box is a dialog by its markup (`role=dialog`/`alertdialog`, `aria-modal`, an open `<dialog>`, or a drawn,
  fixed-position element whose class says modal);
- it holds no field to type in or choose from -- a box asking for a code or a password is never a notice;
- every button drawn in it is an acknowledgement (OK, Close, Dismiss, Got it, an x marked Close). One "Continue",
  "Log out" or "Stay signed in" and it is left alone, because that is a choice, and choices are the person's.

The page is untrusted: only the box's heading comes back, cut short and masked, for the event line.
"""
from __future__ import annotations

import json
import time

from ..interfaces.browser import ICashyBrowser
from ..storage.sanitizer import mask_text

#: Captions (letters only, lower case) that do nothing but close a box.
ACKNOWLEDGEMENTS = ( "ok", "okay", "close", "dismiss", "got it", "x", "close dialog", "close modal", "close this dialog" )
MARK            = "data-cashy-notice"
SETTLE_SECONDS  = 1.5       # a notice can arrive a moment after the accounts are drawn
CLOSE_SECONDS   = 3.0
MAX_BOXES       = 3

#: Finds the first plain notice, marks its acknowledgement button, and returns { heading } -- or null.
FIND_NOTICE_JS = r"""
(function (acks, mark) {
  const drawn = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0'; };
  const words = t => (t || '').toLowerCase().replace(/[×✕✖]/g, ' x ').replace(/[^a-z ]+/g, ' ').replace(/\s+/g, ' ').trim();
  const text = e => words(e.innerText || e.value);
  const isAck = e => { const shown = text(e);                  // what it says, or for an icon what it is called
    return acks.includes(shown || words(e.getAttribute('aria-label') || e.getAttribute('title'))); };
  document.querySelectorAll('[' + mark + ']').forEach(e => e.removeAttribute(mark));
  const boxes = [...document.querySelectorAll('[role=dialog],[role=alertdialog],[aria-modal=true],dialog[open],[class*=modal i]')]
    .filter(e => drawn(e) && (e.matches('[role=dialog],[role=alertdialog],[aria-modal=true],dialog[open]')
                               || getComputedStyle(e).position === 'fixed'));
  for (const box of boxes) {
    const fields = [...box.querySelectorAll('input,select,textarea,[contenteditable=true]')]
      .filter(e => drawn(e) && !['button', 'submit', 'reset', 'hidden', 'image'].includes((e.type || '').toLowerCase()));
    if (fields.length) continue;
    const buttons = [...box.querySelectorAll('button,[role=button],input[type=button],input[type=submit],a[aria-label]')].filter(drawn);
    if (!buttons.length || !buttons.every(isAck)) continue;
    const press = buttons.find(b => ['ok', 'okay', 'got it', 'dismiss'].includes(text(b))) || buttons[0];
    press.setAttribute(mark, '1');
    const head = box.querySelector('h1,h2,h3,h4,[role=heading],[class*=title i],[class*=header i]');
    const named = box.getAttribute('aria-labelledby') && document.getElementById(box.getAttribute('aria-labelledby'));
    return { heading: ((named || head || {}).innerText || 'a notice').trim().split('\n')[0].slice(0, 60) };
  }
  return null;
})(%s, %s)
"""


class AcknowledgeOnlyNoticeDismisser:
    def __init__( self, settle_seconds: float = SETTLE_SECONDS, close_seconds: float = CLOSE_SECONDS ) -> None:
        self._settle, self._close = settle_seconds, close_seconds

    def dismiss( self, browser: ICashyBrowser ) -> str:
        closed: list[ str ] = []
        found = self._find( browser )
        if found is None and self._settle > 0:
            time.sleep( self._settle )
            found = self._find( browser )
        for _ in range( MAX_BOXES ):
            if found is None or not self._press( browser ) or not self._gone( browser ):
                break                                        # a box still showing is not claimed as closed
            closed.append( mask_text( str( found.get( "heading" ) or "a notice" ))[ :60 ])
            found = self._find( browser )
        return "; ".join( closed )

    def _find( self, browser: ICashyBrowser ) -> dict | None:
        try:
            found = browser._evaluate( FIND_NOTICE_JS % ( json.dumps( list( ACKNOWLEDGEMENTS )), json.dumps( MARK )))  # type: ignore[attr-defined]
        except Exception:                                    # noqa: BLE001 -- no notice found is the safe answer
            return None
        return found if isinstance( found, dict ) else None

    @staticmethod
    def _press( browser: ICashyBrowser ) -> bool:
        try:
            buttons = browser.find( f"[{ MARK }]" )
            if len( buttons ) != 1:
                return False
            buttons[ 0 ].click()                             # a real mouse press where it is drawn
            return True
        except Exception:                                    # noqa: BLE001 -- the box stays; the picture still comes
            return False

    def _gone( self, browser: ICashyBrowser ) -> bool:
        """Did the pressed box go away?"""
        deadline = time.monotonic() + self._close
        while self._find( browser ) is not None:
            if time.monotonic() >= deadline:
                return False
            time.sleep( 0.3 )
        return True
