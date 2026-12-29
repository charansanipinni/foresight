"""A free https address for phones, from Cloudflare's cloudflared program.

Phones only allow the microphone on https pages. While this runs, friends who have the
address can open the app, so it is off unless TUNNEL=1 (see start-phones.bat).
The address changes whenever the program starts again.
"""

import ctypes
import logging
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx

from app.config import settings

log = logging.getLogger("safeah")


def stay_awake(on: bool = True) -> None:
    """While the app runs, Windows must not fall asleep by itself: sleep ends every call and the friends' link.
    Nothing is changed in the settings, and closing the lid or pressing power still works."""
    if sys.platform == "win32":
        keep_going, system, screen = 0x80000000, 0x1, 0x2
        ctypes.windll.kernel32.SetThreadExecutionState(keep_going | (system | screen if on else 0))


class Tunnel:
    EVERY = 20  # seconds between two looks at the link

    def __init__(self, program: str, port: int):
        self.command = [str(Path(program).resolve()), "tunnel", "--url", f"http://127.0.0.1:{port}"]
        self.process: subprocess.Popen | None = None
        self.stopped = False
        self.works = False  # a new address needs a minute or more before it opens
        threading.Thread(target=self.watch, daemon=True).start()
        threading.Thread(target=self.run, daemon=True).start()

    def run(self) -> None:
        """Keeps a link open. If the program ends, for example after the laptop slept, it is started again."""
        while not self.stopped:
            self.process = subprocess.Popen(self.command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                                            encoding="utf-8", errors="replace")
            for line in self.process.stderr:  # keep reading, or the program stops when the pipe is full
                found = re.search(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com", line)
                if found and settings.public_url != found[0]:
                    settings.public_url, self.works = found[0], False
                    log.info("Phones can join at %s", found[0])
            settings.public_url = ""
            if not self.stopped:
                log.warning("The friends' link closed. Opening a new one.")
                time.sleep(15)

    def watch(self) -> None:
        """Opens the link like a phone would. If it stays dead while the internet works, asks for a new one."""
        link, bad = "", 0
        while not self.stopped:
            time.sleep(self.EVERY)
            if settings.public_url != link:
                link, bad = settings.public_url, 0
                time.sleep(self.EVERY)  # asking for a new name too early makes this computer remember that it does not exist
                continue
            if not link:
                continue
            if self.opens(f"{link}/api/health"):
                if not self.works:
                    log.info("The friends' link opens: %s", link)
                self.works, bad = True, 0
                continue
            if not self.opens("https://www.cloudflare.com/cdn-cgi/trace"):
                continue  # no internet here: the program connects again by itself, with the same address
            bad += 1
            if bad >= (9 if self.works else 45) and self.process:  # three minutes, or fifteen for a new address, which can be slow
                log.warning("The friends' link does not open any more.")
                self.works, bad = False, 0
                self.process.terminate()  # run() starts it again

    @staticmethod
    def opens(url: str) -> bool:
        try:
            return httpx.get(url, timeout=8).status_code == 200
        except httpx.HTTPError:
            return False

    def terminate(self) -> None:
        self.stopped = True
        if self.process:
            self.process.terminate()


def start(port: int) -> Tunnel | None:
    program = next((str(p) for p in (Path("cloudflared.exe"), Path("cloudflared")) if p.is_file()),
                   shutil.which("cloudflared"))
    if not program:
        log.warning("cloudflared not found, so phones cannot join")
        return None
    return Tunnel(program, port)
