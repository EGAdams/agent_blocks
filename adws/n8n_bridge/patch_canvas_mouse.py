"""Set mouse defaults on the pinned self-hosted n8n editor."""

import argparse
import json
import os
import shutil
import tempfile
from pathlib import Path


EDITOR_VERSION = "2.50.6"
CANVAS_ASSET = "dist/assets/useWorkflowDocumentRenderData-430mROWD.js"
CANVAS_OPTIONS = (
    # Use Vue Flow's native left- and middle-button pan and wheel zoom.
    ('"pan-on-drag":J.value,"pan-on-scroll":``', '"pan-on-drag":J.value,"pan-on-scroll":!1'),
    ('J=m(s?!0:[1]),ut=m(!s||`Shift`)', 'J=m(s?!0:[0,1]),ut=m(`Shift`)'),
    # Restore the same defaults after releasing Ctrl or Space.
    ('ut.value=!0,J.value=[1],ft.value=!1', 'ut.value=`Shift`,J.value=[0,1],ft.value=!1'),
)


def patch_editor( editor: Path ) -> None:
    version = json.loads( ( editor / "package.json" ).read_text() )[ "version" ]
    if version != EDITOR_VERSION:
        raise ValueError( f"expected n8n-editor-ui { EDITOR_VERSION }, found { version }" )

    asset = editor / CANVAS_ASSET
    source = asset.read_text( encoding="utf-8" )
    patched = source
    for original, replacement in CANVAS_OPTIONS:
        if patched.count( original ) == 1 and replacement not in patched:
            patched = patched.replace( original, replacement )
        elif original in patched or patched.count( replacement ) != 1:
            raise ValueError( f"unexpected canvas option near { original }" )

    if patched == source:
        return

    with tempfile.TemporaryDirectory( dir=asset.parent ) as directory:
        replacement_file = Path( directory ) / asset.name
        replacement_file.write_text( patched, encoding="utf-8" )
        shutil.copymode( asset, replacement_file )
        os.replace( replacement_file, asset )


def main() -> None:
    parser = argparse.ArgumentParser( description=__doc__ )
    parser.add_argument( "editor", type=Path, help="path to the installed n8n-editor-ui package" )
    args = parser.parse_args()
    try:
        patch_editor( args.editor )
    except ( OSError, ValueError, KeyError ) as error:
        parser.exit( 1, f"n8n canvas mouse controls: { error }\n" )


if __name__ == "__main__":
    main()
