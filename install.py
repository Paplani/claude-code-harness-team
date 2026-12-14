#!/usr/bin/env python3
"""팀 부가 기능을 1인용 하네스(claude-code-harness v9.1 이상)가 깔린 프로젝트에 얹는다.
사용법: python3 install.py <프로젝트 폴더>            얹기(다시 실행하면 새 판으로 덮어쓴다)
        python3 install.py <프로젝트 폴더> --check    얹혀 있는지와 이 판과 같은지 보기만
        python3 install.py <프로젝트 폴더> --remove   떼어 내기
하는 일:
  1. files/ 아래의 파일을 프로젝트의 같은 자리에 복사한다(.claude/scripts/의 harness_ext.py · team_lib.py · task.py · team-check.py · team-test.py, .claude/docs/의 team.md · team-design.md).
     1인용 하네스의 파일은 건드리지 않는다.
  2. CLAUDE.md에 "팀 방식" 절을 넣는다(표시 줄 사이. 다시 실행하면 바꿔 넣는다).
  3. .claude/settings.json의 허용 목록에 `task.py list`를 넣는다.
  4. .gitignore에 .claude/local/을 넣는다.
팀 방식은 얹은 뒤 harness.json에 team 절을 적고 .claude/scripts/setup.py를 실행해야 켜진다. 표준 라이브러리만 쓴다.
"""
import json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = os.path.join(HERE, "files")
BEGIN = "<!-- 팀 부가 기능 시작: install.py가 넣은 절이다. 손으로 고치지 않는다 -->"
END = "<!-- 팀 부가 기능 끝 -->"
ALLOW = "Bash(.claude/scripts/task.py list:*)"
IGNORE = ".claude/local/"


def die(msg):
    print(msg, file=sys.stderr); sys.exit(1)


def read(p):
    with open(p, encoding="utf-8") as f: return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8") as f: f.write(s)


def listed():
    """files/ 아래의 파일들(프로젝트 기준 경로)"""
    out = []
    for d, _ds, fs in os.walk(FILES):
        for n in sorted(fs):
            if n == ".DS_Store" or n.endswith(".pyc"): continue
            out.append(os.path.relpath(os.path.join(d, n), FILES))
    return sorted(out)


def strip_block(text):
    """CLAUDE.md에서 표시 줄 사이를 뺀다"""
    if BEGIN not in text or END not in text: return text
    a, b = text.index(BEGIN), text.index(END) + len(END)
    head, rest = text[:a].rstrip("\n"), text[b:].lstrip("\n")
    return head + ("\n\n" + rest if rest else "\n")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    mode = flags[0] if flags else ""
    if len(args) != 1 or len(flags) > 1 or mode not in ("", "--check", "--remove"): die(__doc__.split("\n하는 일")[0])
    root = os.path.realpath(args[0])
    P = lambda *a: os.path.join(root, *a)
    lib = P(".claude/scripts/harness_lib.py")
    if not os.path.isfile(lib): die(f"1인용 하네스가 없습니다: {lib}\n먼저 claude-code-harness를 이 프로젝트에 넣으세요.")
    if "def ext_module(" not in read(lib): die("이 프로젝트의 하네스는 부가 기능을 받지 못하는 판입니다. claude-code-harness v9.1 이상으로 올리세요.")
    files = listed()
    md, st, gi = P("CLAUDE.md"), P(".claude/settings.json"), P(".gitignore")
    section = BEGIN + "\n" + read(os.path.join(HERE, "claude-md-section.md")).strip("\n") + "\n" + END

    if mode == "--check":
        bad = [f for f in files if not os.path.isfile(P(f)) or read(P(f)) != read(os.path.join(FILES, f))]
        if not os.path.isfile(md) or section not in read(md): bad.append("CLAUDE.md의 팀 방식 절")
        try: ok = ALLOW in json.loads(read(st)).get("permissions", {}).get("allow", [])
        except (OSError, ValueError): ok = False
        if not ok: bad.append(f".claude/settings.json의 허용 목록({ALLOW})")
        if not os.path.isfile(gi) or IGNORE.rstrip("/") not in [x.strip().rstrip("/") for x in read(gi).splitlines()]: bad.append(f".gitignore의 {IGNORE}")
        if bad: die("이 판과 다르거나 빠진 것:\n" + "\n".join("- " + x for x in bad) + "\n(python3 install.py <프로젝트 폴더>로 다시 얹으세요)")
        print("팀 부가 기능: 이 판과 같습니다"); return

    if mode == "--remove":
        for f in files:
            if os.path.isfile(P(f)): os.remove(P(f))
        if os.path.isfile(md): write(md, strip_block(read(md)))
        if os.path.isfile(st):
            s = json.loads(read(st)); allow = s.get("permissions", {}).get("allow", [])
            if ALLOW in allow:
                allow.remove(ALLOW); write(st, json.dumps(s, ensure_ascii=False, indent=2) + "\n")
        print("팀 부가 기능을 떼어 냈습니다. harness.json의 team 절, .github/CODEOWNERS, .github/workflows/harness-team.yml, .gitignore의 .claude/local/은 직접 지우세요.")
        return

    for f in files:
        os.makedirs(os.path.dirname(P(f)), exist_ok=True)
        shutil.copyfile(os.path.join(FILES, f), P(f))
        if f.endswith(".py") and os.path.basename(f) in ("task.py", "team-check.py", "team-test.py"): os.chmod(P(f), 0o755)
    # CLAUDE.md: "## 변경 이력" 앞에 넣는다(없으면 끝에)
    text = strip_block(read(md)) if os.path.isfile(md) else ""
    mark = "## 변경 이력"
    text = (text[:text.index(mark)].rstrip("\n") + "\n\n" + section + "\n\n" + text[text.index(mark):]) if mark in text else (text.rstrip("\n") + "\n\n" + section + "\n")
    write(md, text)
    # settings.json: 허용 목록
    if os.path.isfile(st):
        s = json.loads(read(st)); allow = s.setdefault("permissions", {}).setdefault("allow", [])
        if ALLOW not in allow:
            allow.append(ALLOW); write(st, json.dumps(s, ensure_ascii=False, indent=2) + "\n")
    # .gitignore
    cur = read(gi) if os.path.isfile(gi) else ""
    if IGNORE.rstrip("/") not in [x.strip().rstrip("/") for x in cur.splitlines()]:
        write(gi, cur + ("" if cur.endswith("\n") or not cur else "\n") + "# 팀 방식: 쉬는 작업의 개인 상태 (task.py가 브랜치를 옮길 때 치워 두는 곳)\n" + IGNORE + "\n")
    print(f"""팀 부가 기능을 얹었습니다: {root}
  파일 {len(files)}개, CLAUDE.md의 팀 방식 절, settings.json 허용 목록, .gitignore
다음 할 일(관리인):
  1. .claude/harness.json에 team 절을 적습니다: "team": {{ "base": "main", "maintainer": "관리인-GitHub-로그인", "deputy": "대리승인자-GitHub-로그인" }}
  2. .claude/scripts/setup.py를 실행합니다(.github/CODEOWNERS와 PR 검사 워크플로를 만들고 GitHub에서 할 일을 보여 줍니다).
  3. 바뀐 파일을 커밋해 main에 올립니다. 설명: .claude/docs/team.md""")


if __name__ == "__main__":
    main()
