from notcrypto.games.base import GameScreen
from notcrypto.games.runaway import RunawayScreen

GAME_SCREENS: dict[str, type[GameScreen]] = {
    "runaway": RunawayScreen,
}
