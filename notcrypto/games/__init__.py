from notcrypto.games.base import GameScreen
from notcrypto.games.colorbynumber import ColorByNumberScreen
from notcrypto.games.minesweeper import MinesweeperScreen
from notcrypto.games.piano import PianoScreen
from notcrypto.games.pleasewait import PleaseWaitScreen
from notcrypto.games.runaway import RunawayScreen

GAME_SCREENS: dict[str, type[GameScreen]] = {
    "runaway": RunawayScreen,
    "colorbynumber": ColorByNumberScreen,
    "piano": PianoScreen,
    "pleasewait": PleaseWaitScreen,
    "minesweeper": MinesweeperScreen,
}
