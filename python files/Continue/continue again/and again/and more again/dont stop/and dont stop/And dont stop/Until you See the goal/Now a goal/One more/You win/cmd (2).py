"""Pydr - Command Prompt viết bằng Python."""
import os
import re
import codecs
import sys
import glob
import shutil
import socket
import getpass
import platform
import subprocess
from datetime import datetime

NT = os.name == "nt"
echo_on = True


def get_version():
    if NT:
        try:
            out = subprocess.check_output("ver", shell=True, text=True).strip()
            if out:
                return out.replace("Microsoft Windows", "Pydr")
        except Exception:
            pass
    return f"Pydr [Version {platform.version()}]"


def banner():
    print(get_version())
    print("(c) Pydr Corporation. All rights reserved.")
    print()


def volume_info():
    drive = os.path.splitdrive(os.getcwd())[0] or "C:"
    label, serial = "", "0000-0000"
    if NT:
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(261)
            ser = ctypes.c_uint32()
            ctypes.windll.kernel32.GetVolumeInformationW(
                drive + "\\", buf, 261, ctypes.byref(ser), None, None, None, 0)
            label = buf.value
            serial = f"{ser.value >> 16:04X}-{ser.value & 0xFFFF:04X}"
        except Exception:
            pass
    return drive[:1], label, serial


def print_volume():
    d, label, serial = volume_info()
    if label:
        print(f" Volume in drive {d} is {label}")
    else:
        print(f" Volume in drive {d} has no label.")
    print(f" Volume Serial Number is {serial}")


def split_args(s):
    return re.findall(r'"[^"]*"|\S+', s)


def unq(s):
    return s.strip('"')


# ---------------- Lệnh nội bộ ----------------

def c_dir(a):
    flags = [x.lower() for x in a if x.startswith("/")]
    paths = [unq(x) for x in a if not x.startswith("/")]
    target = paths[0] if paths else "."
    bare = "/b" in flags
    if os.path.isdir(target):
        folder, entries = os.path.abspath(target), None
    else:
        folder = os.path.abspath(os.path.dirname(target) or ".")
        entries = glob.glob(target)
        if not entries:
            if not bare:
                print_volume()
                print(f"\n Directory of {folder}\n")
            print("File Not Found")
            return
        entries = [os.path.abspath(e) for e in entries]
    if entries is None:
        names = os.listdir(folder)
        entries = [os.path.join(folder, n) for n in names]
        if not bare and os.path.dirname(folder) != folder:
            entries += [os.path.join(folder, "."), os.path.join(folder, "..")]
    entries.sort(key=lambda p: (os.path.basename(p) not in (".", ".."), os.path.basename(p).lower()))
    if bare:
        for e in entries:
            if os.path.basename(e) not in (".", ".."):
                print(os.path.basename(e))
        return
    print_volume()
    print(f"\n Directory of {folder}\n")
    files = dirs = total = 0
    for e in entries:
        try:
            st = os.stat(e)
        except OSError:
            continue
        t = datetime.fromtimestamp(st.st_mtime)
        stamp = f"{t:%m/%d/%Y}  {t:%I:%M %p}"
        name = os.path.basename(e)
        if os.path.isdir(e):
            dirs += 1
            print(f"{stamp}    <DIR>          {name}")
        else:
            files += 1
            total += st.st_size
            print(f"{stamp} {st.st_size:>18,} {name}")
    try:
        free = shutil.disk_usage(folder).free
    except OSError:
        free = 0
    print(f"{files:>16} File(s) {total:>14,} bytes")
    print(f"{dirs:>16} Dir(s)  {free:>14,} bytes free")


def c_cd(a):
    if not a:
        print(os.getcwd())
        return
    a = [x for x in a if x.lower() != "/d"]
    path = unq(" ".join(a))
    try:
        os.chdir(path)
    except OSError:
        print("The system cannot find the path specified.")


def c_cls(a):
    os.system("cls" if NT else "clear")


def c_echo(a, raw=""):
    global echo_on
    text = raw
    if text == "":
        print("ECHO is on." if echo_on else "ECHO is off.")
    elif text.lower() == "on":
        echo_on = True
    elif text.lower() == "off":
        echo_on = False
    elif text[0] == ".":
        print(text[1:])
    else:
        print(text)


def c_type(a):
    if not a:
        print("The syntax of the command is incorrect.")
        return
    for f in a:
        f = unq(f)
        try:
            with open(f, "r", errors="replace") as fh:
                sys.stdout.write(fh.read())
            print()
        except OSError:
            print("The system cannot find the file specified.")


def c_md(a):
    if not a:
        print("The syntax of the command is incorrect.")
        return
    for d in a:
        d = unq(d)
        try:
            os.makedirs(d)
        except FileExistsError:
            print(f"A subdirectory or file {d} already exists.")
        except OSError:
            print("The system cannot find the path specified.")


def c_rd(a):
    flags = [x.lower() for x in a if x.startswith("/")]
    dirs = [unq(x) for x in a if not x.startswith("/")]
    if not dirs:
        print("The syntax of the command is incorrect.")
        return
    for d in dirs:
        if not os.path.isdir(d):
            print("The system cannot find the file specified.")
            continue
        try:
            if "/s" in flags:
                if "/q" not in flags:
                    if input(f"{os.path.abspath(d)}, Are you sure (Y/N)? ").strip().lower() != "y":
                        continue
                shutil.rmtree(d)
            else:
                os.rmdir(d)
        except OSError:
            print("The directory is not empty.")


def c_del(a):
    files = [unq(x) for x in a if not x.startswith("/")]
    if not files:
        print("The syntax of the command is incorrect.")
        return
    for pat in files:
        if os.path.isdir(pat):
            pat = os.path.join(pat, "*")
        found = [f for f in glob.glob(pat) if os.path.isfile(f)]
        if not found:
            print(f"Could Not Find {os.path.abspath(pat)}")
        for f in found:
            try:
                os.remove(f)
            except OSError:
                print("Access is denied.")


def c_copy(a):
    p = [unq(x) for x in a if not x.startswith("/")]
    if len(p) < 2:
        print("The syntax of the command is incorrect.")
        return
    src, dst = p[0], p[1]
    srcs = [f for f in glob.glob(src) if os.path.isfile(f)]
    n = 0
    for f in srcs:
        try:
            shutil.copy2(f, dst)
            n += 1
        except OSError:
            print("Access is denied.")
    if not srcs:
        print("The system cannot find the file specified.")
    print(f"{n:>9} file(s) copied.")


def c_move(a):
    p = [unq(x) for x in a if not x.startswith("/")]
    if len(p) < 2:
        print("The syntax of the command is incorrect.")
        return
    srcs = glob.glob(p[0])
    n = 0
    for f in srcs:
        try:
            shutil.move(f, p[1])
            n += 1
        except (OSError, shutil.Error):
            print("Access is denied.")
    if not srcs:
        print("The system cannot find the file specified.")
    print(f"{n:>9} file(s) moved.")


def c_ren(a):
    p = [unq(x) for x in a]
    if len(p) != 2:
        print("The syntax of the command is incorrect.")
        return
    try:
        os.rename(p[0], os.path.join(os.path.dirname(p[0]), p[1]))
    except OSError:
        print("The system cannot find the file specified.")


def c_ver(a):
    print()
    print(get_version())


def c_date(a):
    n = datetime.now()
    print(f"The current date is: {n:%a %m/%d/%Y}" if "/t" not in [x.lower() for x in a] else f"{n:%a %m/%d/%Y}")


def c_time(a):
    n = datetime.now()
    if "/t" in [x.lower() for x in a]:
        print(f"{n:%I:%M %p}")
    else:
        print(f"The current time is: {n:%H:%M:%S}.{n.microsecond // 10000:02d}")


def c_set(raw):
    if not raw:
        for k in sorted(os.environ, key=str.lower):
            print(f"{k}={os.environ[k]}")
    elif "=" in raw:
        k, v = raw.split("=", 1)
        if v:
            os.environ[k] = v
        else:
            os.environ.pop(k, None)
    else:
        hits = [k for k in sorted(os.environ, key=str.lower) if k.lower().startswith(raw.lower())]
        if not hits:
            print(f"Environment variable {raw} not defined")
        for k in hits:
            print(f"{k}={os.environ[k]}")


def c_path(raw):
    if raw:
        os.environ["PATH"] = raw.lstrip("=")
    else:
        print(f"PATH={os.environ.get('PATH', '')}")


def c_title(raw):
    if NT:
        os.system(f"title {raw}")
    else:
        sys.stdout.write(f"\33]0;{raw}\a")


def c_color(a):
    if NT:
        os.system("color " + " ".join(a))


def c_vol(a):
    print_volume()


def c_hostname(a):
    print(socket.gethostname())


def c_whoami(a):
    print(f"{socket.gethostname().lower()}\\{getpass.getuser().lower()}")


def c_pause(a):
    try:
        input("Press any key to continue . . . ")
    except EOFError:
        pass


def c_help(a):
    print("For more information on a specific command, type HELP command-name")
    rows = [
        ("CD", "Displays the name of or changes the current directory."),
        ("CLS", "Clears the screen."),
        ("COLOR", "Sets the default console foreground and background colors."),
        ("COLS", "Displays or sets the terminal width used to fit live curl streams."),
        ("COPY", "Copies one or more files to another location."),
        ("CURL", "Transfers data from a URL (always sends a User-Agent; use -A to change)."),
        ("DATE", "Displays or sets the date."),
        ("DEL", "Deletes one or more files."),
        ("DIR", "Displays a list of files and subdirectories in a directory."),
        ("ECHO", "Displays messages, or turns command echoing on or off."),
        ("EXIT", "Quits the Pydr program (command interpreter)."),
        ("HELP", "Provides Help information for Pydr commands."),
        ("HOSTNAME", "Displays the computer name."),
        ("MD", "Creates a directory."),
        ("MOVE", "Moves one or more files from one directory to another."),
        ("PATH", "Displays or sets a search path for executable files."),
        ("PAUSE", "Suspends processing of a batch file and displays a message."),
        ("RD", "Removes a directory."),
        ("REN", "Renames a file or files."),
        ("SET", "Displays, sets, or removes environment variables."),
        ("TIME", "Displays or sets the system time."),
        ("TITLE", "Sets the window title for a Pydr session."),
        ("TYPE", "Displays the contents of a text file."),
        ("VER", "Displays the Pydr version."),
        ("VOL", "Displays a disk volume label and serial number."),
        ("WHOAMI", "Displays the current user."),
    ]
    for k, v in rows:
        print(f"{k:<16}{v}")


TERM_COLS = None  # đặt tay bằng lệnh: cols 40
BOUND = re.compile(r"\x1b\[2J(?:\x1b\[3J)?\x1b\[H|\x1b\[H\x1b\[2J")  # mã xóa màn hình giữa các frame
ESC_RE = re.compile(r"(\x1b\[[0-?]*[ -/]*[@-~]|\x1b.)")


def get_cols():
    if TERM_COLS:
        return TERM_COLS
    try:
        return int(os.environ.get("PYDR_COLS") or shutil.get_terminal_size((80, 24)).columns)
    except ValueError:
        return 80


def c_cols(a):
    global TERM_COLS
    if not a:
        print(f"Terminal width: {get_cols()} columns")
    elif a[0].isdigit() and int(a[0]) >= 10:
        TERM_COLS = int(a[0])
    else:
        print("The syntax of the command is incorrect.")


def fit_frame(frame, width):
    """Thu nhỏ một frame ASCII (giữ mã màu) cho vừa chiều rộng terminal."""
    lines = frame.replace("\r", "").split("\n")
    parts_of = [ESC_RE.split(l) for l in lines]
    src_w = max((sum(len(t) for t in pr[0::2]) for pr in parts_of), default=0)
    if src_w <= width:
        return frame
    ratio = src_w / width
    cols = {int(i * ratio) for i in range(width)}
    rows = {int(j * ratio) for j in range(int(len(lines) / ratio) + 1)}
    out, carry = [], ""
    for r, parts in enumerate(parts_of):
        if r in rows:
            line, carry, v = carry, "", 0
            for k, p in enumerate(parts):
                if k % 2:
                    line += p
                else:
                    for ch in p:
                        if v in cols:
                            line += ch
                        v += 1
            out.append(line)
        else:
            carry += "".join(parts[1::2])
    if carry:
        if out:
            out[-1] += carry
        else:
            out.append(carry)
    return "\n".join(out)


class LiveFitter:
    """Nhận dữ liệu stream, tách từng frame (theo mã xóa màn hình) rồi thu nhỏ."""

    def __init__(self, width):
        self.width = width
        self.dec = codecs.getincrementaldecoder("utf-8")("replace")
        self.buf = ""

    def feed(self, data, final=False):
        self.buf += self.dec.decode(data, final)
        res = ""
        while True:
            starts = [m.start() for m in BOUND.finditer(self.buf)]
            if len(starts) >= 2:
                res += fit_frame(self.buf[:starts[1]], self.width)
                self.buf = self.buf[starts[1]:]
            elif len(starts) == 1 and starts[0] > 0:
                res += self.buf[:starts[0]]
                self.buf = self.buf[starts[0]:]
            else:
                break
        if final and self.buf:
            res += fit_frame(self.buf, self.width)
            self.buf = ""
        return res


def out_write(b):
    buf = getattr(sys.stdout, "buffer", None)
    if buf:
        buf.write(b)
        buf.flush()
    else:
        sys.stdout.write(b.decode("utf-8", "replace"))
        sys.stdout.flush()


def c_curl(a):
    import urllib.request
    import urllib.error
    ua = "curl/8.4.1"
    headers, method, data, out = {}, None, None, None
    head_only = show_hdr = follow = False
    fit, cols = True, None
    url = None
    a = [unq(x) for x in a]
    i = 0
    while i < len(a):
        o = a[i]
        nxt = a[i + 1] if i + 1 < len(a) else None
        if o in ("-A", "--user-agent") and nxt is not None:
            ua = nxt
            i += 1
        elif o in ("-H", "--header") and nxt is not None:
            k, _, v = nxt.partition(":")
            if k.strip().lower() == "user-agent":
                ua = v.strip()
            else:
                headers[k.strip()] = v.strip()
            i += 1
        elif o in ("-X", "--request") and nxt is not None:
            method = nxt.upper()
            i += 1
        elif o in ("-d", "--data") and nxt is not None:
            data = nxt.encode()
            i += 1
        elif o in ("-o", "--output") and nxt is not None:
            out = nxt
            i += 1
        elif o == "--cols" and nxt is not None and nxt.isdigit():
            cols = int(nxt)
            i += 1
        elif o == "--raw":
            fit = False
        elif o in ("-I", "--head"):
            head_only = True
        elif o in ("-i", "--include"):
            show_hdr = True
        elif o in ("-L", "--location"):
            follow = True
        elif o.startswith("-"):
            pass  # -s, -k, ... bỏ qua
        elif url is None:
            url = o
        i += 1
    if not url:
        print("curl: try 'curl --help' for more information")
        return
    if "://" not in url:
        url = "http://" + url
    headers["User-Agent"] = ua
    if head_only:
        method = "HEAD"
    elif method is None:
        method = "POST" if data is not None else "GET"
    if data is not None:
        headers.setdefault("Content-Type", "application/x-www-form-urlencoded")

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kw):
            return None

    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        r = opener.open(req, timeout=30)
    except urllib.error.HTTPError as e:
        r = e
    except urllib.error.URLError as e:
        host = re.sub(r"^\w+://", "", url).split("/")[0]
        print(f"curl: (6) Could not resolve host: {host}" if "resolve" in str(e.reason).lower()
              or "getaddrinfo" in str(e.reason).lower() else f"curl: (7) Failed to connect: {e.reason}")
        return
    except Exception as e:
        print(f"curl: (1) {e}")
        return
    if head_only or show_hdr:
        print(f"HTTP/1.1 {r.status if hasattr(r, 'status') else r.code} {r.reason}")
        for k, v in r.headers.items():
            print(f"{k}: {v}")
        print()
    if method == "HEAD":
        return
    # Đọc và in theo từng khối ngay khi server gửi.
    # Tự phát hiện link "live" (stream): không có Content-Length, hoặc khung
    # đầu có mã xóa màn hình / về đầu dòng của ANSI -> chỉnh cho phù hợp:
    # bỏ timeout đọc, ẩn con trỏ khi chạy, trả lại như cũ khi dừng.
    fh = open(out, "wb") if out else None
    tty = (not out) and sys.stdout.isatty()
    wrote = hidden = first = False
    first = True
    markers = (b"\x1b[2J", b"\x1b[H", b"\x1b[1;1H", b"\x1bc")
    fitter = None
    try:
        while True:
            chunk = r.read1(8192) if hasattr(r, "read1") else r.read(8192)
            if not chunk:
                break
            if first:
                first = False
                live = "Content-Length" not in r.headers or any(m in chunk for m in markers)
                if live:
                    if fit and not fh and b"\x1b[" in chunk[:16]:
                        # frame ASCII live: thu nhỏ vừa chiều rộng terminal
                        fitter = LiveFitter(max(10, (cols or get_cols()) - 1))
                    try:
                        r.fp.raw._sock.settimeout(None)
                    except Exception:
                        pass
                    if tty:
                        sys.stdout.write("\x1b[?25l")
                        sys.stdout.flush()
                        hidden = True
            wrote = True
            if fh:
                fh.write(chunk)
            elif fitter:
                text = fitter.feed(chunk)
                if text:
                    out_write(text.encode("utf-8", "replace"))
            else:
                out_write(chunk)
    except KeyboardInterrupt:
        pass  # Ctrl+C dừng stream như curl thật
    finally:
        if fh:
            fh.close()
        r.close()
        if hidden:
            sys.stdout.write("\x1b[?25h")
            sys.stdout.flush()
    if fitter:
        text = fitter.feed(b"", final=True)
        if text:
            out_write(text.encode("utf-8", "replace"))
    if wrote and not out:
        sys.stdout.write("\33[0m\n")
        sys.stdout.flush()


def external(line):
    if NT:
        subprocess.call(line, shell=True)
        return
    first = split_args(line)[0].strip('"')
    if shutil.which(first) is None:
        print(f"'{first}' is not recognized as an internal or external command,")
        print("operable program or batch file.")
    else:
        subprocess.call(line, shell=True)


ARGS_CMDS = {
    "dir": c_dir, "cd": c_cd, "chdir": c_cd, "cls": c_cls, "type": c_type,
    "md": c_md, "mkdir": c_md, "rd": c_rd, "rmdir": c_rd, "del": c_del,
    "erase": c_del, "copy": c_copy, "move": c_move, "ren": c_ren,
    "rename": c_ren, "ver": c_ver, "date": c_date, "time": c_time,
    "color": c_color, "vol": c_vol, "hostname": c_hostname,
    "whoami": c_whoami, "pause": c_pause, "help": c_help, "curl": c_curl, "cols": c_cols,
}
RAW_CMDS = {"set": c_set, "path": c_path, "title": c_title}
ALL = set(ARGS_CMDS) | RAW_CMDS.keys() | {"echo", "exit"}


def run(line):
    line = line.strip()
    if not line:
        return True
    if line.startswith("@"):
        line = line[1:].strip()
    if re.match(r"^[A-Za-z]:$", line):
        try:
            os.chdir(line + "\\" if NT else line)
        except OSError:
            print("The system cannot find the drive specified.")
        return True
    m = re.match(r"^([A-Za-z]+)(.*)$", line)
    name, rest = (m.group(1).lower(), m.group(2)) if m else ("", line)
    if name not in ALL or (rest and rest[0] not in " \t\\/.:"):
        external(line)
        return True
    if NT and re.search(r"[|<>&]", re.sub(r'"[^"]*"', "", rest)):
        subprocess.call(line, shell=True)
        return True
    if name == "exit":
        return False
    if name == "echo":
        c_echo(None, rest[1:] if rest[:1] == " " else rest)
    elif name in RAW_CMDS:
        RAW_CMDS[name](rest.strip())
    else:
        r = rest
        if name == "cd" and r.startswith(("\\", "/", ".")):
            r = " " + r
        ARGS_CMDS[name](split_args(r))
    return True


def enable_ansi():
    """Bật mã màu/điều khiển ANSI cho console Windows."""
    if NT:
        try:
            import ctypes
            k = ctypes.windll.kernel32
            h = k.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if k.GetConsoleMode(h, ctypes.byref(mode)):
                k.SetConsoleMode(h, mode.value | 0x0004)
            k.SetConsoleOutputCP(65001)
        except Exception:
            os.system("")


def main():
    enable_ansi()
    banner()
    while True:
        try:
            line = input((os.getcwd() + ">") if echo_on else "")
        except EOFError:
            break
        except KeyboardInterrupt:
            print()
            continue
        try:
            if not run(line):
                break
        except KeyboardInterrupt:
            print()
        print()


if __name__ == "__main__":
    main()
