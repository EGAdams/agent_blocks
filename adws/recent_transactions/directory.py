"""Which organization an account belongs to, by its last four digits.

ORG 1 (ROL Finance): every last four in Known_Credit_Cards_and_Banks.xlsx. ORG 3: an account that is not
in it, or that EG has listed in account_orgs.json (his own). The override wins over the workbook."""
from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from .models import OrgDecision

ROL_FINANCE_ORG = 1
OTHER_ORG       = 3
WORKBOOK        = Path.home() / "rol_finances" / "readable_documents" / "Known_Credit_Cards_and_Banks.xlsx"
OVERRIDES       = Path( __file__ ).with_name( "account_orgs.json" )
_NS             = { "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main" }


def workbook_last4s( path: Path ) -> set[ str ]:
    """Column C ("Last 4") of the first sheet, read with the standard library only."""
    with zipfile.ZipFile( path ) as book:
        shared = [ "".join( t.text or "" for t in si.iter( f"{{{ _NS[ 'm' ] }}}t" ))
                   for si in ElementTree.fromstring( book.read( "xl/sharedStrings.xml" )).findall( "m:si", _NS )]
        sheet = ElementTree.fromstring( book.read( "xl/worksheets/sheet1.xml" ))
    found: set[ str ] = set()
    for cell in sheet.iter( f"{{{ _NS[ 'm' ] }}}c" ):
        if not re.fullmatch( r"C\d+", cell.get( "r", "" )):
            continue
        value = cell.find( "m:v", _NS )
        if value is None or value.text is None:
            continue
        text = shared[ int( value.text )] if cell.get( "t" ) == "s" else value.text
        if re.fullmatch( r"\d{4}", text.strip()):
            found.add( text.strip())
    return found


class WorkbookOrgDirectory:
    def __init__( self, workbook: Path = WORKBOOK, overrides: Path = OVERRIDES ):
        self._workbook = workbook
        self._overrides = overrides

    def org_for( self, last4: str ) -> OrgDecision:
        if not re.fullmatch( r"\d{4}", last4 or "" ):
            return OrgDecision( org_id=OTHER_ORG, known=False, reason="the account's last four digits are unknown" )
        mine = json.loads( self._overrides.read_text()) if self._overrides.is_file() else {}
        if last4 in mine:
            return OrgDecision( org_id=int( mine[ last4 ]), known=True, reason=f"{ last4 } is listed in account_orgs.json" )
        if last4 in workbook_last4s( self._workbook ):
            return OrgDecision( org_id=ROL_FINANCE_ORG, known=True, reason=f"{ last4 } is in the known accounts workbook" )
        return OrgDecision( org_id=OTHER_ORG, known=False, reason=f"{ last4 } is not in the known accounts workbook" )
