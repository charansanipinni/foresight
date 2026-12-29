"""A free https address for phones, from Cloudflare's cloudflared program.

Phones only allow the microphone on https pages. While this runs, friends who have the
address can open the app, so it is off unless TUNNEL=1 (see start-phones.bat).
The address changes whenever the program starts again.
"""

import logging
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from app.config import settings

log = logging.getLogger("safeah")


class Tunnel:
    def __init__(self, program: str, port: int):
        self.command = [str(Path(program).resolve()), "tunnel", "--url", f"http://127.0.0.1:{port}"]
        self.process: subprocess.Popen | None = None
        self.stopped = False
        threading.Thread(target=self.run, daemon=True).start()

    def run(self) -> None:
        """Keeps a link open. If the program ends, for example after the laptop slept, it is started again."""
        while not self.stopped:
            self.process = subprocess.Popen(self.command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                                            encoding="utf-8", errors="replace")
            for line in self.process.stderr:  # keep reading, or the program stops when the pipe is full
                found = re.search(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com", line)
                if found and settings.public_url != found[0]:
                    settings.public_url = found[0]
                    log.info("Phones can join at %s", found[0])
            settings.public_url = ""
            if not self.stopped:
                log.warning("The friends' link closed. Opening a new one.")
                time.sleep(15)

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
