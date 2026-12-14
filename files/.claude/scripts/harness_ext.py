"""팀 부가 기능(claude-code-harness-team)의 연결 파일. 1인용 하네스에는 이 파일이 없다.
1인용의 훅과 스크립트는 harness_lib.ext()로 이 모듈을 찾아 아래 함수만 부른다(연결 지점). 그 밖의 팀 판정은 team_lib.py에 있다.
  LABEL                               알림 글 앞에 붙는 이름
  active(root, conf)                  이 프로젝트에서 켜져 있나(harness.json에 team 절이 있나. 모양이 틀렸으면 켜진 채로 모두 막는다)
  state(root, sid)                    지금 써도 되는 상태인가 → (참·거짓, 이유, 작업 정보)   [여러 훅, chat.py, run.py]
  protect(P)                          보호 훅의 팀 규칙(Rules). P는 protect.py 모듈             [protect.py]
  approval(root, info, name, kind, via)  이 승인 말을 받나 → (받음, 알릴 글, 승인 줄 끝에 붙일 글)  [record-user.py, agy-bridge.py]
  session_head(root, ok, why, info)   시작글 머리                                             [session-start.py]
  head_part(root)                     그 머리가 시작글에서 차지할 자리                          [records.py]
  changed_files(root, start, git) · record_skip()   이번에 바꾼 파일 세기                      [changed-files.py]
  scope_fn(root, conf) · private_dirs()             작업 범위 판정, 개인 기록 폴더             [scope-check.py]
  review_exclude()                    검토 복사본에서 뺄 폴더                                  [claude-review.py]
  before_commit(root)                 인계 커밋을 막을 이유                                    [handoff-commit.py]
  setup_problems · setup_apply · setup_notes        team 절 확인, CODEOWNERS·워크플로 만들기, 안내  [setup.py]
"""
import os, re, subprocess, sys

sys.dont_write_bytecode = True                      # 프로젝트에 __pycache__를 만들지 않는다
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import team_lib as L

LABEL = "팀 방식"
BAD = "harness.json의 team 절의 모양이 틀렸습니다(\"team\": { \"base\": …, \"maintainer\": …, \"deputy\": … } 꼴이어야 합니다). 관리인이 고친 뒤 .claude/scripts/setup.py --check로 확인하세요"


def active(root, conf=None):
    """harness.json에 team 절이 있으면 켜진 것이다. 값의 모양이 틀려도 켜진 것으로 본다(1인용으로 조용히 내려가지 않고, 아래에서 쓸 수 없는 상태로 답한다)."""
    c = conf if conf is not None else L.read_json(os.path.join(root, ".claude/harness.json"))
    return isinstance(c, dict) and "team" in c


def state(root, sid=None):
    t = L.team(root)
    if t is None: return False, BAD, {}
    return L.writable_state(root, sid, t)


def approval(root, info, name, kind, via="chat"):
    """작업 브랜치에서는 허용 목록의 승인만 받는다(기능 = 관문 ①·②, 공통 = 없음). 요구사항·설계 승인은 공통 작업 PR의 승인으로 한다.
    요구 변경(취소)도 받지 않는다(설계 변경은 공통 작업 브랜치에서 올린다). 받는 승인에는 줄 끝에 승인자 이름을 붙인다."""
    allowed = L.TEAM_APPROVE.get((info or {}).get("kind"), ())
    if kind == "취소":
        if via == "agy": return False, "팀 방식에서는 승인을 취소하지 않습니다. 설계 변경은 공통 작업 브랜치(common/…)에서 PR로 올리세요", ""
        return False, "팀 방식에서는 이 말로 승인을 취소하지 않습니다. 설계 변경은 공통 작업 브랜치(common/…)에서 PR로 올리세요. 바뀌는 곳은 decisions.md에 남겨 두세요.", ""
    if name not in allowed:
        if via == "agy": return False, f"팀 방식에서 이 브랜치는 '{name}' 승인을 받지 않습니다(기능 브랜치: 관문 ①·②만, 공통 브랜치: 없음). 요구사항·설계 승인은 공통 작업 PR을 관리인이 승인하는 것으로 합니다", ""
        return False, (f"'{name} 승인'은 기록하지 않았습니다. 팀 방식에서 요구사항·설계 승인은 공통 작업 PR을 관리인이 승인하는 것으로 합니다"
                       + ("(이 기능 브랜치에서 받는 승인: 관문 ①, 관문 ②)." if allowed else "(공통 작업 브랜치에서는 승인 말을 받지 않습니다).")), ""
    return True, "", " | " + L.user_name(root)


def session_head(root, okay, why, info):
    t = L.team(root)
    if t is None: return L.ext_blocked(BAD).session_head(root, okay, why, info)
    return _team_head(root, t, okay, why, info)


def _team_head(ROOT, team, okay, why, info):
    """팀 방식의 머리글: 지금 작업, 쓸 수 없는 상태면 그 이유, main의 공유 문서가 바뀌었는지, 담당이 다른지."""
    if not okay:
        return (f"!! 팀 방식: 지금은 작업할 수 없는 상태입니다. {why}\n"
                "   이 창에서는 파일을 고치거나 커밋하지 말고(훅이 막습니다) 먼저 사용자에게 이 사실을 알리세요. 읽기는 됩니다. 아래 기록은 다른 작업의 것일 수 있습니다.")
    m, me = info.get("meta") or {}, L.user_name(ROOT)
    out = [f"[팀] 작업 {info['task']}({L.KIND_KO[info['kind']]} 작업) · 브랜치 {info['branch']} · 담당 {m.get('owner', '?')} · 범위 {', '.join(m.get('scope') or []) or '없음'}. "
           f"브랜치를 옮기거나 {team['base']}의 변경을 받는 일은 사용자가 터미널에서 .claude/scripts/task.py로 합니다. 끝난 작업의 결정은 .claude/tasks/에 있습니다."]
    if m.get("owner") and m["owner"] != me: out.append(f"!! 이 작업의 담당은 {m['owner']}입니다(지금 사용자: {me}). 사용자에게 알리세요.")
    try:
        ob = f"origin/{team['base']}"
        mb = subprocess.run(["git", "-C", ROOT, "merge-base", ob, "HEAD"], capture_output=True, text=True).stdout.strip()
        if mb and subprocess.run(["git", "-C", ROOT, "diff", "--quiet", mb, ob, "--", *team["shared"]], capture_output=True).returncode == 1:
            out.append(f"!! {team['base']}의 공유 문서(요구사항·설계)가 바뀌었습니다. 사용자에게 이 세션을 끝낸 뒤 터미널에서 `.claude/scripts/task.py sync`를 실행해 달라고 하세요(세션이 열려 있으면 task.py가 돌지 않습니다).")
    except OSError:
        pass
    return "\n".join(out)


def head_part(root):
    return {"팀 머리글": 700}                         # 시작글 맨 위의 [팀] 줄과 !! 알림의 자리


def changed_files(root, start, git):
    """이 브랜치의 자기 커밋만 센다(main을 병합해 들어온 남의 변경은 빼고) + 커밋 안 한 변경."""
    files = set()
    for c in git("rev-list", "--first-parent", "--no-merges", f"{start}..HEAD").stdout.split():
        files |= set(git("diff-tree", "--no-commit-id", "--name-only", "--no-renames", "-r", "-z", c).stdout.split("\0"))
    files |= set(git("diff", "--name-only", "-z", "--no-renames", "HEAD").stdout.split("\0"))
    return files


def record_skip():
    return (".claude/tasks/",)


def scope_fn(root, conf):
    """작업 범위(task.json의 scope) 안인가를 보는 함수. 범위가 없으면 늘 참."""
    k = L.task_of(L.branch(root))
    m = L.task_meta(root, k[2]) if k else None
    scope, task = (m.get("scope") or [], k[2]) if m else ([], "")
    return lambda p: not scope or L.task_scope_ok(p, scope, task)


def private_dirs():
    return (".claude/local/",)


def review_exclude():
    return (".claude/tasks", ".claude/local")       # 다른 작업의 기록과 개인 상태는 검토자에게 주지 않는다


def before_commit(root):
    if L.merging(root): return "병합 중입니다. 충돌을 풀고 커밋한 뒤 다시 하세요"
    okay, why, _ = state(root)
    return "" if okay else why


# ════════════ 보호 훅의 팀 규칙 ════════════
# 쓸 수 없는 상태(base 브랜치, 작업이 아닌 브랜치, 끝낸 작업, 개인 상태가 다른 작업 것, 다른 작업에서 시작한 세션)의 쓰기·커밋,
# 작업 종류가 바꿀 수 없는 파일(기능 작업의 공유 문서·하네스 파일, 공통 작업의 코드), 작업 범위(task.json의 scope) 밖,
# .claude/tasks/·.claude/reviews/ 쓰기(스크립트만 쓴다), .claude/local/ 읽기·쓰기(다른 작업의 개인 기록),
# 허용 목록 밖의 Git 명령(브랜치를 옮기거나 합치는 일은 사용자가 터미널에서 task.py로), task.py의 list 말고 다른 명령.
# 팀 판정은 쓰기·명령을 검사할 때만 한다(읽기 도구에서는 git을 띄우지 않는다).
# 아래 함수들은 protect.py 안에 있던 그대로다. protect(P)가 protect.py의 이름들(ROOT, block, rel …)을 이 모듈에 묶은 뒤에만 불린다.
TEAM, SID, _TS = None, "", None
nfc = L.nfc


def team_state():
    """팀 방식에서 지금 써도 되는 상태인가: (참·거짓, 이유, 작업 정보). 한 번만 판정한다."""
    global _TS
    if _TS is None: _TS = L.writable_state(ROOT, SID or None, TEAM)
    return _TS

def is_local(r):
    """다른 작업의 개인 기록을 치워 둔 곳(.claude/local/). 팀 방식에서는 읽지도 쓰지도 않는다."""
    return r is not None and (r == ".claude/local" or r.startswith(".claude/local/"))

def team_write(r, how):
    """팀 방식의 쓰기 규칙. 걸리면 막는다."""
    c = L.path_class(r, TEAM, CONF)
    if c == "local": block(f"다른 작업의 개인 기록입니다. 읽지도 쓰지도 않습니다: {r} ({how})")
    ok, why, info = team_state()
    if not ok: block(f"{why} ({how}: {r})")
    if c == "task": block(f"이 파일은 스크립트만 씁니다(task.py): {r} ({how})")
    if r == ".claude/reviews" or r.startswith(".claude/reviews/"): block(f"이 파일은 스크립트만 씁니다(claude-review.py): {r} ({how})")
    if c == "claude": block(f"팀 방식에서는 .claude/ 아래에서 작업 기록(인계·결정·보고서)만 씁니다: {r} ({how})")
    if c != "record":
        ok, why = L.kind_allows(info["kind"], r, TEAM, CONF)
        if not ok: block(f"{why}: {r} ({how})")
        scope = info["meta"].get("scope") or []
        if not L.task_scope_ok(r, scope, info["task"], how):
            block(f"작업 범위 밖입니다: {r} ({how}). 범위: {', '.join(scope)}. 넓히려면 사용자가 터미널에서 `task.py scope`를 씁니다")

def team_tree(p, cur_cwd, how):
    """팀 방식: 폴더를 통째로 지우거나 옮길 때, 그 안의 추적 파일마다 쓰기 규칙을 본다(rm -rf .github, git rm -r . 같은 경우)."""
    if not TEAM: return
    r = rel(p, cur_cwd)
    if r is None or not os.path.isdir(os.path.join(ROOT, r)): return
    try: got = subprocess.run(["git", "-C", ROOT, "-c", "core.quotepath=false", "ls-files", "-z", "--", r or "."], capture_output=True, timeout=20).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError): block(f"폴더 안의 파일을 확인하지 못해 막습니다: {p} ({how})")
    for f in got.split("\0"):
        if f: team_write(nfc(f), how)

def covers_local(r):
    """이 폴더를 통째로 뒤지면 .claude/local/(다른 작업의 개인 기록)이 함께 읽히는가"""
    return r is not None and (r in ("", ".claude") or is_local(r)) and os.path.isdir(os.path.join(ROOT, ".claude/local"))

GREP_VAL = {"grep": ("efmABCdD", {"--regexp", "--file", "--max-count", "--after-context", "--before-context", "--context", "--include", "--exclude", "--exclude-dir",
                                  "--exclude-from", "--label", "--directories", "--devices", "--binary-files"}),
            "rg": ("efgtTmABCjdEMr", {"--regexp", "--file", "--glob", "--iglob", "--type", "--type-not", "--max-count", "--after-context", "--before-context", "--context", "--threads",
                                      "--max-depth", "--encoding", "--replace", "--max-columns", "--max-filesize", "--sort", "--sortr", "--color", "--colors", "--pre", "--pre-glob",
                                      "--ignore-file", "--type-add", "--type-clear", "--engine", "--path-separator", "--context-separator"}),
            "git": ("efmABC", {"--max-depth", "--threads", "--max-count", "--after-context", "--before-context", "--context"})}

def grep_parse(kind, args):
    """grep·rg·git grep의 인자를 가른다 → (경로 인자, 짧은 옵션 글자, 긴 옵션, {옵션: 값들}). 값을 받는 옵션의 값과 검색어는 경로가 아니다."""
    shorts, longs = GREP_VAL[kind]
    pos, letters, flags, vals, pat, k, n = [], set(), set(), {}, False, 0, len(args)
    while k < n:
        x = args[k]; k += 1
        if x == "--": pos += args[k:]; break
        if x.startswith("--"):
            key, eq, val = x.partition("=")
            flags.add(key)
            if not eq and key in longs and k < n: val, eq = args[k], "="; k += 1
            if eq: vals.setdefault(key, []).append(val)
            if key in ("--regexp", "--file", "--files"): pat = True   # rg --files는 검색어가 없다
        elif x.startswith("-") and len(x) > 1:
            for i, ch in enumerate(x[1:], 1):
                letters.add(ch)
                if ch in shorts:
                    val = x[i + 1:]
                    if not val and k < n: val = args[k]; k += 1
                    vals.setdefault("-" + ch, []).append(val)
                    if ch in "ef": pat = True
                    break
        else: pos.append(x)
    return (pos if pat else pos[1:]), letters, flags, vals

def local_args(name, cands, cwd):
    for c in cands:
        if c and is_local(rel(c, cwd)): block(f"다른 작업의 개인 기록입니다. 읽지도 쓰지도 않습니다: {c} ({name})")

def team_reads(name, args, cur_cwd):
    """팀 방식: .claude/local/(다른 작업의 개인 기록)을 읽게 되는 명령을 막는다. 검색어와 옵션 값은 경로로 보지 않는다."""
    if name in ("echo", "printf"): return
    if name in ("grep", "egrep", "fgrep", "rg"):
        paths, letters, flags, vals = grep_parse("rg" if name == "rg" else "grep", args)
        local_args(name, paths + vals.get("-f", []) + vals.get("--file", []), cur_cwd)
        if name == "rg": deep = "u" in letters or bool(flags & {"--no-ignore", "--no-ignore-vcs", "--unrestricted"})
        else:
            deep = bool(letters & {"r", "R"}) or bool(flags & {"--recursive", "--dereference-recursive"}) or "recurse" in vals.get("-d", []) + vals.get("--directories", [])
            if any(v.strip("'\"*/") in ("local", ".claude") for v in vals.get("--exclude-dir", [])): deep = False
        if deep and any(covers_local(rel(a, cur_cwd)) for a in (paths or ["."])): block(f"{LOCAL_MSG} ({name})")
        return
    cands, srcs, prev = [], [], ""
    SKIP = {"tar": ("--exclude",), "rsync": ("--exclude",), "zip": ("-x",)}.get(name, ())                    # 값이 빼는 무늬인 옵션
    DEST = {"tar": ("-C", "--directory", "-f", "--file"), "cp": ("-t", "--target-directory")}.get(name, ())   # 값이 받는 쪽·묶음 파일인 옵션
    for x in args:
        if prev in SKIP: pass                                    # 빼는 무늬는 경로가 아니다
        elif x.startswith("-"):
            if "=" in x and not x.startswith("--exclude"): cands.append(x.split("=", 1)[1])   # --exclude=.claude/local은 빼는 것이다
        else:
            cands.append(x)
            if "=" in x: cands.append(x.split("=", 1)[1])          # dd if=…
            if prev not in DEST: srcs.append(x)
        prev = x
    local_args(name, cands, cur_cwd)
    # 저장소나 .claude를 통째로 복사·묶는 경우(원본 쪽만 본다. 받는 쪽과 푸는 쪽은 읽기가 아니다)
    if name in ("cp", "rsync", "scp", "ditto"): srcs = srcs if name == "cp" and any(a in ("-t", "--target-directory") or a.startswith("--target-directory=") for a in args) else srcs[:-1]
    elif name == "tar": srcs = srcs if any(a == "--create" or (not a.startswith("--") and a.lstrip("-")[:1] and set(a.lstrip("-")) & set("cru") and (a.startswith("-") or a is args[0])) for a in args[:3]) else []
    elif name == "zip": srcs = srcs[1:]                              # 첫 인자는 만들 zip 파일
    else: srcs = []
    if srcs and not any(".claude" in a for k, a in enumerate(args) if a.startswith("--exclude") or (k and args[k - 1] in ("--exclude", "-x"))):
        for a in srcs:
            if covers_local(rel(a, cur_cwd)) and os.path.isdir(os.path.join(cur_cwd or ROOT, a)):
                block(f"다른 작업의 개인 기록(.claude/local/)이 함께 들어갑니다. .claude/local을 빼고(tar·rsync는 --exclude=.claude/local, zip은 -x) 하거나 폴더를 좁히세요 ({name} {a})")

def team_git_reads(sub, rest, cwd):
    """팀 방식: git 명령이 .claude/local/을 읽게 되는 경우(작업 트리 밖 비교·검색인 --no-index, 경로 인자)."""
    if sub in ("commit", "check-ignore"): return                 # -m의 글은 경로가 아니다. check-ignore는 내용을 읽지 않는다
    if sub == "grep":
        paths, letters, flags, vals = grep_parse("git", rest)
        local_args("git grep", paths + vals.get("-f", []), cwd)
        if "--no-index" in flags and "--exclude-standard" not in flags and any(covers_local(rel(a, cwd)) for a in (paths or ["."])): block(f"{LOCAL_MSG} (git grep --no-index)")
        return
    WORD = ("-S", "-G", "--grep", "--author", "--committer", "--format", "--pretty", "--since", "--until", "-m")     # 이 옵션들의 값은 글이지 경로가 아니다
    local_args(f"git {sub}", [x.split("=", 1)[1] if x.startswith("-") and "=" in x else x for k, x in enumerate(rest)
                              if (not x.startswith("-") or "=" in x) and not x.startswith(WORD) and not (k and rest[k - 1] in WORD)], cwd)
    if "--no-index" in rest and any(not x.startswith("-") and covers_local(rel(x, cwd)) and os.path.isdir(os.path.join(cwd or ROOT, x)) for x in rest):
        block(f"{LOCAL_MSG} (git {sub} --no-index)")

GITENV = ("GIT_DIR=", "GIT_WORK_TREE=", "GIT_INDEX_FILE=", "GIT_NAMESPACE=", "GIT_CONFIG", "GIT_OBJECT_DIRECTORY=", "GIT_COMMON_DIR=")

LOCAL_MSG = "다른 작업의 개인 기록(.claude/local/)이 함께 읽힙니다. Grep 도구를 쓰거나 --exclude-dir=local을 붙이거나 폴더를 좁히세요"

GIT_READ = {"status", "diff", "log", "show", "blame", "grep", "ls-files", "ls-tree", "cat-file", "rev-parse", "rev-list", "merge-base", "diff-tree",
            "for-each-ref", "show-ref", "describe", "shortlog", "check-ignore", "name-rev", "version", "help", "var"}

def team_git(sub, rest, gopt, cur_cwd, agent):
    """팀 방식에서 세션이 쓰는 Git 명령은 허용 목록만. 브랜치를 옮기거나 합치는 일은 사용자가 터미널에서 한다(task.py)."""
    if any(o in ("-c", "--bare", "--no-replace-objects") or o.startswith(("--git-dir", "--work-tree", "--config-env", "--exec-path", "--namespace")) for o in gopt):
        block("팀 방식에서는 git의 전역 옵션(-c, --git-dir 등)을 쓰지 않습니다")
    pos = [x for x in rest if not x.startswith("-")]
    flags = [x for x in rest if x.startswith("-") and x != "--"]
    if sub in GIT_READ:
        for k, x in enumerate(rest):
            if x.startswith("--output="): check_write(x.split("=", 1)[1], cur_cwd, agent, f"git {sub} --output")
            elif x == "--output" and k + 1 < len(rest): check_write(rest[k + 1], cur_cwd, agent, f"git {sub} --output")
            elif x.startswith("--outp") and "--output".startswith(x.split("=", 1)[0]): block(f"git {sub}의 --output은 줄이지 말고 --output=<파일>로 적으세요")
        return
    if sub in ("add", "mv", "rm", "commit", "push"):
        ok, why, info = team_state()
        if not ok: block(f"{why} (git {sub})")
    if sub == "add": return
    if sub == "rm":                                       # 경로마다의 검사는 아래의 원래 검사가 한다. 여기서는 폴더 안의 파일을 본다
        for x in pos: team_tree(gpath(x), cur_cwd, "git rm")
        return
    if sub == "mv":
        pos = [gpath(x) for x in pos]
        for x in pos: check_write(x, cur_cwd, agent, "git mv")
        if len(pos) >= 2:
            for x in landing(pos[:-1], pos[-1], cur_cwd): check_write(x, cur_cwd, agent, "git mv")
        for x in pos[:-1]:
            inside = protected_inside(rel(x, cur_cwd))
            if inside: block(f"이 폴더를 옮기면 보호 파일이 함께 사라집니다: {inside} (git mv {x})")
            team_tree(x, cur_cwd, "git mv")
        return
    if sub == "commit":
        skip, amend = False, False
        for x in rest:                                    # -m 등의 값은 옵션이 아니다
            if skip: skip = False
            elif x in ("-m", "--message", "-F", "--file", "-C", "-c", "--author", "--date", "-t", "--template"): skip = True
            elif len(x) >= 4 and x.startswith("--") and "--amend".startswith(x): amend = True
        if amend: block("팀 방식에서는 커밋을 고쳐 쓰지 않습니다(git commit --amend). 새 커밋으로 남기세요")
        return
    if sub == "push":
        cur = team_state()[2].get("branch", "")
        if any(f not in ("-u", "--set-upstream", "-n", "--dry-run", "-q", "--quiet", "-v", "--verbose") for f in flags) or pos not in ([], ["origin"], ["origin", cur], ["origin", "HEAD"]):
            block(f"팀 방식에서는 지금 브랜치만 올립니다: git push -u origin {cur}. 그 밖의 push(강제·삭제·다른 브랜치)는 사용자가 터미널에서 합니다")
        return
    if sub == "fetch":
        if any(f not in ("-q", "--quiet", "-v", "--verbose", "-n", "--dry-run", "--all", "--no-tags") for f in flags) or len(pos) > 2 or any(":" in x or x.startswith("+") for x in pos):
            block("팀 방식에서는 git fetch를 기본 꼴로만 씁니다: git fetch origin")
        return
    if sub == "branch" and all(x in ("-a", "--all", "-r", "--remotes", "-v", "-vv", "--show-current", "--list", "-l") for x in rest): return
    if sub == "remote" and rest in ([], ["-v"]): return
    if sub == "config" and len(rest) == 2 and rest[0] == "--get": return
    if sub == "stash" and rest[:1] in (["list"], ["show"]): return
    if sub == "restore" and flags and all(o in ("--staged", "-S") for o in flags): return   # 스테이징 취소(-- 는 flags에 없다)
    if sub == "archive":
        for k, x in enumerate(rest):
            if x in ("-o", "--output") and k + 1 < len(rest): check_write(rest[k + 1], cur_cwd, agent, "git archive")
            elif x.startswith("--output="): check_write(x.split("=", 1)[1], cur_cwd, agent, "git archive")
            elif x.startswith("-o") and len(x) > 2: check_write(x[2:], cur_cwd, agent, "git archive")
        return
    block(f"팀 방식에서 Claude 세션은 git {sub}을(를) 하지 않습니다. 이 명령은 사용자가 터미널에서 합니다(브랜치를 만들고 옮기고 합치는 일은 .claude/scripts/task.py)")


def merging_base():
    """팀 방식: origin/<base>를 병합하다 충돌로 멈춘 상태이고, 작업 트리의 설계_요약.md가 base의 것(승인된 것)과 같은가."""
    try:
        if not L.merging(ROOT) or not team_state()[0]: return False
        g = lambda *a: subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True, timeout=20).stdout.strip()
        ob = f"origin/{TEAM['base']}"
        if not g("rev-parse", "-q", "--verify", "MERGE_HEAD") or g("rev-parse", "-q", "--verify", "MERGE_HEAD") != g("rev-parse", "-q", "--verify", ob + "^{commit}"): return False
        return any(n == "설계 확인" and h and h == sha(SUMMARY) for n, h in L.base_approvals(ROOT, TEAM, team_state()[2].get("kind"), ob))
    except Exception:
        return False


class Rules:
    """protect.py의 연결 지점(X.…)이 부르는 것."""
    def __init__(self): self._sid = ""
    @property
    def sid(self): return self._sid
    @sid.setter
    def sid(self, v):
        global SID, _TS
        self._sid = SID = v or ""; _TS = None

    def write(self, r, how): team_write(r, how)

    def read(self, r, kind):
        if not is_local(r): return
        if kind == "chdir": block("다른 작업의 개인 기록입니다. 읽지도 쓰지도 않습니다: .claude/local (env -C)")
        block(f"다른 작업의 개인 기록입니다. {'검색하지 않습니다' if kind == 'grep' else '읽지 않습니다'}: {r}")

    def reads(self, name, args, cwd): team_reads(name, args, cwd)

    def command(self, name, args, assigns, cwd):
        if (name == "git" and any(a.startswith(GITENV) for a in assigns)) or (name in ("export", "declare", "typeset", "readonly") and any(a.startswith(GITENV) for a in args)):
            block("팀 방식에서는 git에 GIT_DIR·GIT_WORK_TREE 같은 환경변수를 주지 않습니다")
        if name != "git": team_reads(name, args, cwd)   # .claude/local/을 읽게 되는 명령(git은 하위 명령을 알고 나서 본다)
        # 작업을 만들고 옮기고 끝내는 task.py는 사용자가 터미널에서 실행한다. 세션은 목록(list)만 본다
        toks = [name] + args if name == "task.py" else args if name in ("bash", "sh", "zsh", "dash", "source", ".", "env", "exec") or re.match(r"python[0-9.]*$", name) else []
        at = next((k for k, x in enumerate(toks) if os.path.basename(x) == "task.py"), -1)
        if at >= 0 and toks[at + 1:at + 2] != ["list"]:
            block("task.py는 사용자가 터미널에서 실행합니다(작업 시작·옮기기·맞추기·끝내기). Claude 세션은 `task.py list`만 실행할 수 있습니다")

    def git(self, sub, rest, gopt, gcwd, agent):
        team_git_reads(sub, rest, gcwd)
        if any(o.startswith(("--git-dir", "--work-tree", "--namespace")) for o in gopt):   # -C가 어디를 가리키든: 이 저장소를 밖에서 다루는 길
            block("팀 방식에서는 git의 --git-dir·--work-tree 옵션을 쓰지 않습니다")
        if rel(gcwd or ROOT, None) is not None:           # 이 저장소 안에서 도는 git만 본다
            team_git(sub, rest, gopt, gcwd, agent)

    def tree(self, p, cwd, how): team_tree(p, cwd, how)

    def design_closed(self):
        return f"아직 요구사항이 {TEAM['base']}에 없습니다(관문 ⓪). 요구사항 PR이 merge된 뒤 사용자가 터미널에서 `task.py sync`를 실행해야 설계 문서를 쓸 수 있습니다"

    def app_closed(self, st, h):
        if st == "승인" and h == sha(SUMMARY): return None
        if merging_base(): return None               # task.py sync의 병합이 충돌로 멈춘 동안: 새 설계는 이미 base의 것이다(승인 기록은 충돌을 푼 뒤 sync가 적는다)
        return f"설계가 아직 {TEAM['base']}에 없거나, 받아 온 뒤에 {TEAM['base']}의 설계_요약.md가 바뀌었습니다(설계 확인). 설계 PR이 merge된 뒤 사용자가 터미널에서 `task.py sync`를 실행해야 앱 코드를 쓸 수 있습니다"


def protect(P):
    """protect.py(P)의 이름을 이 모듈에 묶고 규칙 묶음을 돌려준다. team 절의 모양이 틀렸으면 쓰기와 git(읽기 말고)을 모두 막는 대역을 돌려준다."""
    global TEAM, ROOT, CONF, SID, _TS, block, rel, check_write, landing, protected_inside, gpath, sha, SUMMARY
    ROOT, CONF, TEAM, SID, _TS = P.ROOT, P.CONF, L.team(P.ROOT, P.CONF), "", None
    if TEAM is None: return L.ext_blocked(BAD).protect(P)
    SUMMARY = P.SUMMARY
    # protect.py가 아직 읽히는 중에 불린다: 함수는 쓸 때 찾는다
    block, rel, gpath, sha = (lambda *a: P.block(*a)), (lambda *a: P.rel(*a)), (lambda *a: P.gpath(*a)), (lambda *a: P.sha(*a))
    check_write, landing, protected_inside = (lambda *a: P.check_write(*a)), (lambda *a: P.landing(*a)), (lambda *a: P.protected_inside(*a))
    return Rules()


# ════════════ setup.py의 팀 부분 ════════════
def setup_problems(root, conf):
    if not isinstance(conf, dict) or "team" not in conf: return []
    return L.team_problems(conf["team"])              # 값이 null이거나 모양이 틀려도 문제로 알린다


def _workflow(T):
    to = T["base"] + (", " + T["release"] if T.get("release") else "")     # release가 있으면 출시 PR도 본다(base에서 올린 것인지만)
    return f"""# 하네스 팀 방식의 PR 검사. setup.py가 만든 파일이다. 설명: .claude/docs/team.md
# base 브랜치의 워크플로·스크립트·설정으로 돈다. PR의 코드는 체크아웃하지도 실행하지도 않는다(git으로 읽기만 한다).
# 결과는 PR 머리 커밋의 커밋 상태 "harness-team"으로 남는다. 브랜치 보호의 필수 검사에 이 이름을 건다.
name: harness-team
on:
  pull_request_target:
    types: [opened, synchronize, reopened, ready_for_review, edited]
    branches: [{to}]
  push:
    branches: [{T["base"]}]
permissions:
  contents: read
  pull-requests: read
  statuses: write
concurrency:
  group: harness-team-${{{{ github.event.pull_request.number || 'push' }}}}
  cancel-in-progress: ${{{{ github.event_name == 'pull_request_target' }}}}
jobs:
  check:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
        with:
          ref: {T["base"]}
          fetch-depth: 0
          persist-credentials: true   # PR의 커밋을 받아 오는 데(fetch) 쓴다. PR의 코드는 실행하지 않는다
      - name: PR 검사
        env:
          GITHUB_TOKEN: ${{{{ github.token }}}}
        run: python3 -I .claude/scripts/team-check.py ci
"""


def _gi_has(GI):
    return os.path.exists(GI) and any(x.strip().rstrip("/") == ".claude/local" for x in open(GI, encoding="utf-8").read().splitlines())


def setup_apply(root, conf, check):
    """team 절이 있으면 .github/CODEOWNERS · .github/workflows/harness-team.yml · .gitignore의 .claude/local/을 만들고(check면 보기만) 남은 문제를 돌려준다.
    이 컴퓨터의 파일만 본다(네트워크를 쓰지 않는다)."""
    T = L.team(root, conf)
    if T is None: return []
    P = lambda *a: os.path.join(root, *a)
    CO, WF, GI = P(".github/CODEOWNERS"), P(".github/workflows/harness-team.yml"), P(".gitignore")
    WORKFLOW = _workflow(T)
    gi_has = lambda: _gi_has(GI)
    mode = "--check" if check else ""
    if mode != "--check":   # 없는 것만 만든다(있는 파일은 덮어쓰지 않는다)
        made = []
        if not os.path.exists(CO):
            os.makedirs(os.path.dirname(CO), exist_ok=True)
            with open(CO, "w", encoding="utf-8") as f:
                f.write(f"# 하네스 팀 방식: 모든 PR은 관리인의 승인이 필요하다(작성자가 관리인이면 대리 승인자). 줄을 더할 때는 이 두 사람만 적는다.\n* @{T['maintainer']} @{T['deputy']}\n")
            made.append(".github/CODEOWNERS")
        if not os.path.exists(WF):
            os.makedirs(os.path.dirname(WF), exist_ok=True)
            with open(WF, "w", encoding="utf-8") as f: f.write(WORKFLOW)
            made.append(".github/workflows/harness-team.yml")
        if not gi_has():
            with open(GI, "a", encoding="utf-8") as f:
                if os.path.exists(GI) and os.path.getsize(GI) and open(GI, "rb").read()[-1:] != b"\n": f.write("\n")
                f.write(".claude/local/\n")
            made.append(".gitignore(.claude/local/)")
        if made: print("팀 방식 파일을 만들었습니다: " + ", ".join(made))
    def team_bad():
        out = []
        co = open(CO, encoding="utf-8").read() if os.path.exists(CO) else None
        if co is None: out.append(".github/CODEOWNERS가 없습니다")
        elif not L.codeowners_ok(co, T): out.append(f".github/CODEOWNERS의 모든 줄의 소유자는 @{T['maintainer']}와 @{T['deputy']} 두 사람뿐이어야 하고 `* @{T['maintainer']} @{T['deputy']}` 줄이 있어야 합니다")
        wf = open(WF, encoding="utf-8").read() if os.path.exists(WF) else None
        if wf is None: out.append(".github/workflows/harness-team.yml이 없습니다")
        elif wf != WORKFLOW: out.append(".github/workflows/harness-team.yml이 setup.py가 만드는 것과 다릅니다(team.base나 team.release를 바꿨으면 지우고 setup.py를 다시 실행하세요)")
        if not gi_has(): out.append(".gitignore에 .claude/local/이 없습니다")
        if L.branch(root) == T["base"]:
            old = L.base_records(root, "HEAD")
            if old: out.append(f"{T['base']}에 1인용 때의 작업 기록이 남아 있습니다({', '.join(old[:3])}{' 등' if len(old) > 3 else ''}). 팀 방식에서는 {T['base']}의 기록 파일이 비어 있어야 합니다. "
                               f"남길 것은 .claude/tasks/solo/ 아래로 옮기고(git mv) 나머지는 지워(git rm) 커밋한 뒤 다시 하세요")
        m = re.search(r"(\d+)\.(\d+)", subprocess.run(["git", "--version"], capture_output=True, text=True).stdout)
        if not m or (int(m.group(1)), int(m.group(2))) < (2, 38): out.append("Git 2.38 이상이 필요합니다(팀 방식의 검토 뒤 변경 판정이 git merge-tree --write-tree를 씁니다)")
        return out
    return team_bad()


def setup_notes(root, conf):
    T = L.team(root, conf)
    if T is None: return
    print(f"""
팀 방식: 관리인 @{T['maintainer']} · 대리 승인자 @{T['deputy']} · base {T['base']}
GitHub에서 관리인이 한 번 할 일({T['base']} 브랜치 보호. Settings → Branches 또는 Rules):
  1. PR 필수(직접 push 금지) · 승인 1명 이상 · 코드 소유자 검토 필수 · 새 커밋이 오면 지난 승인 무효
  2. 필수 상태 검사에 harness-team 추가("병합 전 최신 상태 필수"는 켜지 않습니다)
  3. 관리자도 예외 없음(규칙 우회 금지)
  4. 병합 방식은 Squash와 Merge commit만(Rebase and merge는 끕니다)
  5. 위 보호를 켠 뒤에 요구사항·설계 PR을 올립니다(보호 전에 {T['base']}에 들어간 문서는 승인된 것으로 볼 근거가 없습니다)
브랜치 보호를 쓸 수 없는 저장소에서는 검사가 표시로만 남습니다(권고 방식). 이때 "{T['base']}에 있는 것이 승인된 것"은 팀의 약속일 뿐입니다.
작업은 터미널에서 .claude/scripts/task.py start feat/<이름> 으로 시작합니다. 설명: .claude/docs/team.md""")
    if T.get("release"):
        print(f"""
출시 브랜치 {T['release']}({T['base']}에 모은 것을 PR로 올립니다). {T['release']}에도 브랜치 보호를 겁니다:
  1. PR 필수(직접 push 금지) · 승인 1명 이상 · 코드 소유자 검토 필수 · 관리자도 예외 없음
  2. 필수 상태 검사에 harness-team-release 추가({T['base']}에서 올린 PR만 통과합니다)
  3. 출시 PR은 merge 버튼에서 Create a merge commit을 고릅니다(Squash로 합치면 다음 출시 PR에서 충돌이 납니다)
  4. {T['release']}를 직접 고치는 급한 수정(hotfix)은 두지 않습니다. 고칠 것은 {T['base']}에서 작업 브랜치로 고친 뒤 다시 출시합니다
저장소의 기본 브랜치(Settings → General → Default branch)는 {T['base']}로 둡니다. PR의 대상이 처음부터 {T['base']}로 잡힙니다.""")
