"""Tic-Tac-Toe engine for the GitHub profile README.

Flow: a visitor clicks a cell in README -> a pre-filled issue titled
``ttt|move|<0-8>`` (or ``ttt|new``) is opened -> the ``game.yml`` workflow
runs this script -> the move is applied, the bot answers, README is re-rendered.

Usage:
    python game/ttt.py render                 # re-render README from state
    python game/ttt.py play "<issue title>" <github_user>
"""

from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "game" / "state.json"
README_FILE = ROOT / "README.md"
MESSAGE_FILE = ROOT / "game" / ".message.md"

REPO = "selimnnr/selimnnr"
HUMAN, BOT, EMPTY = "X", "O", ""
BOT_MISTAKE_RATE = 0.2  # keeps the bot beatable
START_MARK, END_MARK = "<!-- TTT:START -->", "<!-- TTT:END -->"
LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6),
         (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]


# --------------------------------------------------------------------------- #
# State
# --------------------------------------------------------------------------- #
def new_game(state: dict | None = None) -> dict:
    stats = (state or {}).get("stats", {"human": 0, "bot": 0, "draw": 0})
    history = (state or {}).get("history", [])
    return {"board": [EMPTY] * 9, "status": "playing", "stats": stats, "history": history}


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return new_game()


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# Game logic
# --------------------------------------------------------------------------- #
def winner(board: list[str]) -> str | None:
    for a, b, c in LINES:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a]
    return "draw" if all(board) else None


def minimax(board: list[str], player: str) -> tuple[int, int | None]:
    result = winner(board)
    if result == BOT:
        return 1, None
    if result == HUMAN:
        return -1, None
    if result == "draw":
        return 0, None

    best_score, best_move = (-2, None) if player == BOT else (2, None)
    for i in [i for i, v in enumerate(board) if not v]:
        board[i] = player
        score, _ = minimax(board, HUMAN if player == BOT else BOT)
        board[i] = EMPTY
        if (player == BOT and score > best_score) or (player == HUMAN and score < best_score):
            best_score, best_move = score, i
    return best_score, best_move


def bot_move(board: list[str]) -> int:
    free = [i for i, v in enumerate(board) if not v]
    if random.random() < BOT_MISTAKE_RATE:
        return random.choice(free)
    _, move = minimax(board[:], BOT)
    return move if move is not None else random.choice(free)


def finish(state: dict, result: str) -> str:
    state["status"] = result
    key = {"X": "human", "O": "bot", "draw": "draw"}[result]
    state["stats"][key] += 1
    return {
        "X": "You beat the bot. Nice one!",
        "O": "The bot wins this round. Try again!",
        "draw": "It's a draw.",
    }[result]


def play(title: str, user: str) -> str:
    state = load_state()
    match = re.fullmatch(r"ttt\|(new|move\|([0-8]))", title.strip())
    if not match:
        return "Unrecognized command. Please use the links on the profile README."

    if match.group(1) == "new":
        state = new_game(state)
        save_state(state)
        return "A new game has started. Make your move on the profile!"

    cell = int(match.group(2))
    if state["status"] != "playing":
        return "This game is already over. Click **New game** on the profile to start again."
    if state["board"][cell]:
        return f"Cell {cell + 1} is already taken. Pick another one."

    state["board"][cell] = HUMAN
    log = f"@{user} played {cell + 1}"
    result = winner(state["board"])
    if result:
        message = finish(state, result)
    else:
        reply = bot_move(state["board"])
        state["board"][reply] = BOT
        log += f", bot replied {reply + 1}"
        result = winner(state["board"])
        message = finish(state, result) if result else (
            f"You played **{cell + 1}**, the bot replied **{reply + 1}**. Your turn!")

    state["history"] = ([log] + state["history"])[:5]
    save_state(state)
    return message


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #
def issue_link(title: str) -> str:
    body = "Just click **Submit new issue**. The board updates in about 30 seconds."
    return f"https://github.com/{REPO}/issues/new?title={quote(title)}&body={quote(body)}"


def render_cell(i: int, value: str, playing: bool) -> str:
    if value:
        icon = "x" if value == HUMAN else "o"
        return f'<img src="game/assets/{icon}.svg" width="56" height="56" alt="{value}" />'
    img = f'<img src="game/assets/empty.svg" width="56" height="56" alt="Cell {i + 1}" />'
    return f'<a href="{issue_link(f"ttt|move|{i}")}">{img}</a>' if playing else img


def render(state: dict) -> str:
    playing = state["status"] == "playing"
    rows = []
    for r in range(3):
        cells = "".join(
            f"\n      <td align=\"center\">{render_cell(r * 3 + c, state['board'][r * 3 + c], playing)}</td>"
            for c in range(3))
        rows.append(f"    <tr>{cells}\n    </tr>")

    status = {
        "playing": "Your move: click an empty cell. You play <strong>X</strong>.",
        "X": "<strong>You won!</strong>",
        "O": "<strong>The bot won.</strong>",
        "draw": "<strong>Draw.</strong>",
    }[state["status"]]
    stats = state["stats"]
    history = "<br />\n  ".join(state["history"]) or "No moves yet. Be the first!"
    new_game_badge = (
        f'<a href="{issue_link("ttt|new")}">'
        '<img src="https://img.shields.io/badge/New_game-0d1117?style=for-the-badge&logoColor=white" alt="New game" /></a>')

    return f"""{START_MARK}
<div align="center">
  <table>
{chr(10).join(rows)}
  </table>
  <p>{status}</p>
  <p>{new_game_badge}</p>
  <p><sub>Players <strong>{stats['human']}</strong> &middot; Bot <strong>{stats['bot']}</strong> &middot; Draws <strong>{stats['draw']}</strong></sub></p>
  <p><sub>{history}</sub></p>
</div>
{END_MARK}"""


def write_readme(state: dict) -> None:
    text = README_FILE.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(START_MARK) + r".*?" + re.escape(END_MARK), re.S)
    if not pattern.search(text):
        raise SystemExit("TTT markers not found in README.md")
    README_FILE.write_text(pattern.sub(lambda _: render(state), text), encoding="utf-8")


def main() -> None:
    if len(sys.argv) >= 2 and sys.argv[1] == "render":
        state = load_state()
        save_state(state)
        write_readme(state)
    elif len(sys.argv) >= 4 and sys.argv[1] == "play":
        message = play(sys.argv[2], sys.argv[3])
        write_readme(load_state())
        MESSAGE_FILE.write_text(message + "\n", encoding="utf-8")
        print(message)
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
