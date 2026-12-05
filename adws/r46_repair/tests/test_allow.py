import pytest

from r46_repair.allow import ApproveAllow
from r46_repair.desktop import DesktopFailed


class World:
    """A relay and its desktop: asking raises a fresh box; Allow on it connects."""
    def __init__( self, old=(), fresh=( 9, )):
        self.boxes, self.fresh, self.presses, self.up = list( old ), list( fresh ), [], False

    def connected( self ):
        return self.up

    def ask( self ):
        self.boxes += self.fresh

    def run( self, spec ):
        if spec[ "op" ] == "boxes":
            return { "boxes": list( self.boxes )}
        self.presses.append(( spec[ "handle" ], spec[ "button" ]))
        self.boxes.remove( spec[ "handle" ])
        self.up = spec[ "button" ] == "Allow"
        return {}


def approve( world, words="yes" ):
    return ApproveAllow( world, world, pause=lambda s: None, tries=2 ).approve( "EG", words )


def test_old_boxes_are_cancelled_and_only_the_fresh_one_allowed():
    world = World( old=[ 1 ])
    assert approve( world )[ "connected" ]
    assert world.presses == [( 1, "Cancel" ), ( 9, "Allow" )]


def test_nothing_is_pressed_without_a_persons_words():
    world = World()
    with pytest.raises( DesktopFailed ):
        approve( world, words=" " )
    assert world.presses == []


def test_two_fresh_boxes_allow_neither():
    world = World( fresh=[ 8, 9 ])
    with pytest.raises( DesktopFailed ):
        approve( world )
    assert world.presses == []


def test_connected_already_presses_nothing():
    world = World()
    world.up = True
    assert not approve( world )[ "pressed" ]
