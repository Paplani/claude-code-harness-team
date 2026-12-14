#!/usr/bin/env python3
"""팀 부가 기능의 시험. 1인용 하네스의 harness-test.py(같은 폴더)를 불러 그 도구(fresh, want, script …)로 팀 섹션을 돌린다.
사용법: .claude/scripts/team-test.py [-v] [--only "제목 일부"]
팀 부가 기능을 얹은 저장소에서 돌린다(임시 복사본에서 시험하므로 저장소는 바뀌지 않는다). 1인용 쪽 시험은 harness-test.py가 한다.
"""
import importlib.util, os, sys

sys.dont_write_bytecode = True                      # 프로젝트에 __pycache__를 만들지 않는다
_spec = importlib.util.spec_from_file_location("harness_test", os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness-test.py"))
ht = importlib.util.module_from_spec(_spec); sys.modules["harness_test"] = ht
_spec.loader.exec_module(ht)
globals().update({k: x for k, x in vars(ht).items() if not k.startswith("__")})   # fresh, p, want, has, script, v … 를 그대로 쓴다

# ════════════════════════════ 팀 방식 ════════════════════════════
# bare 원격 하나와 작업 폴더 둘(관리인 A, 팀원 B)로 본다. GitHub의 PR merge는 셋째 복사본에서 git merge로 흉내 낸다.
# task.py는 "이 폴더에서 Claude 세션이 돌고 있는가"를 보므로(시험 프로세스가 살아 있는 주인으로 보인다) 부르기 전에 ctx/owner를 지운다.
TEAM = {}   # remote · A · B (섹션이 이어 쓴다)


def tg(root, *args):
    """git -C root … → R(stdout과 stderr를 합친다)"""
    return run(["git", "-C", root, "-c", "user.email=t@t"] + list(args), merge=True)


def at(root):
    v.P = root


def tk(*args):
    """task.py 인자… → R(합침)"""
    for f in ("owner",):
        try: os.remove(p(CTX, f))
        except OSError: pass
    return script("task.py", *args, merge=True, cwd=v.P)


def tc(*args, pre_=True):
    """team-check.py check(끝내기 전) → R"""
    br = cap(tg(v.P, "branch", "--show-current").out)
    return script("team-check.py", "check", "--base", "origin/main", "--head", "HEAD", "--branch", br, *(["--pre"] if pre_ else []), *args, merge=True, cwd=v.P)


def hc(msg):
    """인계의 '반영한 지시' 행을 지금 줄 수에 맞추고 handoff-commit.py → R"""
    n = len(lines(read(p(USERLOG))))
    s = re.sub(r"(\| *반영한 지시 *\|)[^\n]*", lambda m: m.group(1) + f" 사용자지시.md {n}줄까지 |", read(p(HANDOFF)), count=1)
    gates = [g for g in ("관문 ⓪", "관문 ①", "관문 ②") if re.search(rf"\| {g} \| 승인 \|", read(p(APPROVALS)))]
    s = re.sub(r"(\| *통과한 관문 *\|)[^\n]*", lambda m: m.group(1) + f" {', '.join(gates) or '없음'} |", s, count=1)
    write(p(HANDOFF), s)
    return script("handoff-commit.py", msg, merge=True, cwd=v.P)


def merge_pr(br, squash=False, to="main", remote=None):
    """GitHub에서 PR을 merge한 것처럼 원격의 base(to)에 넣는다"""
    m = t("merger." + str(time.time_ns()))
    run(["git", "clone", "-q", "-b", to, remote or TEAM["remote"], m], merge=True)
    if squash:
        tg(m, "merge", "-q", "--squash", "origin/" + br); tg(m, "-c", "user.name=GitHub", "commit", "-qm", br + " (squash)")
    else:
        tg(m, "-c", "user.name=GitHub", "merge", "-q", "--no-ff", "-m", "Merge " + br, "origin/" + br)
    return tg(m, "push", "-q", "origin", "HEAD:" + to).rc


def review_file(lens, name, body, sha=None):
    """검토 결과 파일을 claude-review.py가 쓰는 모양으로 만든다 → 저장소 기준 경로"""
    sha = sha or cap(tg(v.P, "rev-parse", "HEAD").out)
    at = f"20261212-1500{len(os.listdir(p('.claude/reviews'))) if os.path.isdir(p('.claude/reviews')) else 0:02d}"   # 만든 차례대로 시각이 늦어진다
    rel = f".claude/reviews/{name}_{lens}_neon_{at}_1.md"
    os.makedirs(p(".claude/reviews"), exist_ok=True)
    write(p(rel), f"<!-- 대상: {name} · 관점: {lens} · 엔진: agy · 모델: neon · 시각: {at} -->\n<!-- 검토 커밋: {sha} -->\n\n{body}")
    return rel


def findings_table(name, rel, how="고침"):
    os.makedirs(p(".claude/state/reports"), exist_ok=True)
    write(p(f".claude/state/reports/{name}_지적표.md"),
          f"검토 결과: {rel}\n\n| 번호 | 문제 | 심각도 | 처리 | 이유 | 원문 위치 |\n|---|---|---|---|---|---|\n| 1 | 빠진 것 | 중요 | {how} | 이유 | a:1 |\n")


ONE = "### 지적 1 [중요] 빠진 것\n위치: a:1\n\n지적 합계: 1\n"


def team_new():
    """팀 설정을 main에 올린 원격과 관리인의 작업 폴더(A)를 만든다"""
    fresh()
    json_edit(p(".claude/harness.json"), lambda c: c.update(team={"base": "main", "maintainer": "kim-lead", "deputy": "lee-dep"}))
    shutil.copy(os.path.join(SRC, ".claude/handoff/_성공기준.md"), p(".claude/handoff"))
    git("branch", "-M", "main"); git("config", "user.name", "김관리"); git("config", "user.email", "a@t")
    TEAM.update(remote=t("remote." + str(time.time_ns()) + ".git"), A=v.P)
    run(["git", "init", "-q", "--bare", "-b", "main", TEAM["remote"]], merge=True)


def sec_팀_설정과_보호():
    # 1인용(team 절 없음): 팀 명령은 돌지 않고, 팀 규칙도 하나도 돌지 않는다
    fresh()
    r = tk("list")
    want(r.rc, 2, "1인용에서 task.py는 돌지 않는다"); has(r.out, "팀 방식이 아닙니다", "1인용 안내")
    want(wr(p("docs/x.md")), 0, "1인용: 브랜치 이름과 상관없이 쓴다")
    want(sh_("git switch -c x"), 0, "1인용: git 허용 목록이 없다")
    # 설정
    team_new()
    json_edit(p(".claude/harness.json"), lambda c: c["team"].update(deputy="kim-lead"))
    r = script("setup.py", "--check", merge=True)
    want(r.rc, 1, "관리인과 대리 승인자가 같으면 걸린다"); has(r.out, "서로 다른 사람", "같은 사람 안내")
    json_edit(p(".claude/harness.json"), lambda c: c["team"].update(deputy="lee-dep"))
    r = script("setup.py", "--check", merge=True)
    want(r.rc, 1, "팀 파일이 없으면 --check가 걸린다"); has(r.out, "CODEOWNERS가 없습니다", "없는 파일 안내")
    r = script("setup.py", merge=True)
    want(r.rc, 0, f"setup.py가 팀 파일을 만든다: {r.out[-300:]}")
    has(read(p(".github/CODEOWNERS")), "* @kim-lead @lee-dep", "CODEOWNERS에 두 사람")
    has(read(p(".github/workflows/harness-team.yml")), "pull_request_target", "워크플로는 base의 코드로 돈다")
    hasnt(read(p(".github/workflows/harness-team.yml")), "github.event.pull_request.head", "워크플로는 PR의 코드를 체크아웃하지 않는다")
    has(r.out, "필수 상태 검사에 harness-team", "GitHub 설정 안내")
    want(script("setup.py", "--check", merge=True).rc, 0, "만든 뒤에는 --check 통과")
    append(p(".github/CODEOWNERS"), "docs/ @kim-lead\n")
    want(script("setup.py", "--check", merge=True).rc, 1, "CODEOWNERS에 한 사람만 적힌 줄이 있으면 걸린다")
    sed_d(p(".github/CODEOWNERS"), r"^docs/")
    has(read(p(".github/workflows/harness-team.yml")), "    branches: [main]\n  push:", "워크플로는 base로 가는 PR에서만 돈다")
    write(p(HANDOFF), "# 옛 인계\n"); write(p(APPROVALS), "- 2026-01-01 00:00:00 | 관문 ① | 승인 | 없음 | old\n- 2026-01-01 00:00:00 | 관문 ② | 승인 | 없음 | old\n"); commit("1인용 때의 기록")
    r = script("setup.py", "--check", merge=True)
    want(r.rc, 1, "base에 1인용 때의 기록이 남아 있으면 걸린다"); has(r.out, "1인용 때의 작업 기록", "옛 기록 안내")
    git("rm", "-q", HANDOFF, APPROVALS); commit("옛 기록 지움")
    want(script("setup.py", "--check", merge=True).rc, 0, "옛 기록을 지우면 통과")
    want(lib('import team_lib as L; print(L.path_class("docs/spec/a.md", {"shared": ["요구사항.md", "docs/spec/"]}, {}))'), "shared", "team.shared의 폴더 항목은 그 안의 파일을 모두 공유 문서로 본다")
    want(lib('import team_lib as L; print(L.path_class("docs/spec", {"shared": ["요구사항.md", "docs/spec/"]}, {}))'), "shared", "team.shared의 폴더 그 자체도 공유 문서 쪽이다(mkdir)")
    append(p(".github/CODEOWNERS"), "docs/ @kim-lead @lee-dep @other\n")
    want(script("setup.py", "--check", merge=True).rc, 1, "CODEOWNERS에 다른 사람이 끼면 걸린다(그 사람의 승인으로도 통과하게 된다)")
    sed_d(p(".github/CODEOWNERS"), r"^docs/")
    commit("하네스 설치(팀 방식)"); git("remote", "add", "origin", TEAM["remote"])
    want(tg(v.P, "push", "-q", "-u", "origin", "main").rc, 0, "main을 올린다")

    # base 브랜치: 쓰지 못하고, 개인 상태도 남기지 않는다
    want(wr(p("docs/x.md")), 2, "main에서는 쓰지 않는다"); has(read(t("e")), "main에서는 작업하지 않습니다", "main 안내")
    want(sh_("git commit -m x"), 2, "main에서는 커밋하지 않는다")
    want(sh_("git status"), 0, "main에서도 읽는 명령은 된다")
    want(rd(p("docs/a.md")), 0, "main에서도 읽기는 된다")
    out = user("안녕하세요")
    has(out, "기록하지 않았습니다", "main에서 한 말은 기록하지 않고 알린다"); want(os.path.exists(p(USERLOG)), False, "main에서는 사용자지시.md를 만들지 않는다")
    out = start("startup")
    has(out, "!! 팀 방식: 지금은 작업할 수 없는 상태", "시작글이 쓸 수 없는 상태를 알린다"); want(os.path.exists(p(CTX, "owner")), False, "쓸 수 없는 상태의 시작글은 ctx에 쓰지 않는다")
    want(script("handoff-commit.py", "x", merge=True, cwd=v.P).rc, 1, "main에서는 인계 커밋을 하지 않는다")
    want(script("run.py", merge=True, cwd=v.P).rc, 2, "main에서는 run.py가 시작하지 않는다")
    want(script("chat.py", merge=True, cwd=v.P).rc, 2, "main에서는 chat.py가 시작하지 않는다")

    # team 절의 모양이 틀렸으면 1인용으로 조용히 내려가지 않는다: 켜진 채로 쓰기·커밋·기록을 모두 막고 알린다
    good = json.loads(read(p(".claude/harness.json")))["team"]
    for val in (True, "main", [], None):
        tag = f"team 절이 {json.dumps(val)}"
        json_edit(p(".claude/harness.json"), lambda c: c.update(team=val))
        want(wr("docs/a.md"), 2, f"{tag}: 쓰기를 막는다"); has(read(t("e")), "team 절의 모양이 틀렸습니다", f"{tag}: 이유를 알린다")
        want(rd("docs/a.md"), 0, f"{tag}: 읽기는 된다")
        want(sh_("git commit --allow-empty -m x"), 2, f"{tag}: 커밋을 막는다"); want(sh_("git status"), 0, f"{tag}: git status는 된다")
        for c in ("git diff --output=docs/pwn.md", "git show HEAD --output docs/pwn.md", "git -c core.fsmonitor=x status", "echo hi > docs/b.md"):
            want(sh_(c), 2, f"{tag}: 막혀야 하는 명령: {c}")
        has(user("관문 ⓪ 승인"), "team 절의 모양이 틀렸습니다", f"{tag}: 사용자 말을 기록하지 않고 알린다")
        want(os.path.exists(p(USERLOG)), False, f"{tag}: 사용자지시.md를 만들지 않는다"); hasnt(read(p(APPROVALS)), "관문 ⓪", f"{tag}: 1인용 승인으로 기록하지 않는다")
        has(start("startup"), "team 절의 모양이 틀렸습니다", f"{tag}: 시작글이 알린다"); want(os.path.exists(p(CTX, "owner")), False, f"{tag}: 시작 훅이 ctx에 쓰지 않는다")
        want(script("handoff-commit.py", "x", merge=True, cwd=v.P).rc, 1, f"{tag}: 인계 커밋을 하지 않는다")
        want(script("run.py", merge=True, cwd=v.P).rc, 2, f"{tag}: run.py가 시작하지 않는다")
        r = script("setup.py", "--check", merge=True, cwd=v.P)
        want(r.rc, 1, f"{tag}: setup.py --check가 걸린다"); has(r.out, "team 절이 없거나 모양이 틀렸습니다", f"{tag}: setup.py가 알린다")
    r = tk("start", "feat/x")
    want(r.rc, 2, "team 절의 모양이 틀렸으면 task.py도 돌지 않는다"); has(r.out, "team 절의 모양이 틀렸습니다", "task.py가 모양이 틀렸다고 알린다")
    json_edit(p(".claude/harness.json"), lambda c: c.update(team={}))
    r = tk("start", "feat/x")
    want(r.rc, 2, "team 절에 빠진 것이 있으면 task.py start가 돌지 않는다"); has(r.out, "team.maintainer", "task.py가 빠진 것을 알린다")
    json_edit(p(".claude/harness.json"), lambda c: c.update(team=dict(good, base=123)))
    r = tk("start", "feat/x")
    want(r.rc, 2, "team.base의 모양이 틀려도 task.py start가 돌지 않는다(기본값으로 덮기 전의 값을 본다)"); has(r.out, "team.base", "task.py가 team.base를 알린다")
    want(tk("list").rc != 2 or "team 절" not in tk("list").out, True, "task.py list는 설정 검사에 걸리지 않는다")
    json_edit(p(".claude/harness.json"), lambda c: c.update(team=good))
    want(script("setup.py", "--check", merge=True, cwd=v.P).rc, 0, "team 절을 되돌리면 정상")

    # 작업 시작
    for bad in ("feature/x", "feat/UPPER", "feat/a b", "main", "feat/"):
        want(tk("start", bad).rc != 0, True, f"틀린 브랜치 이름은 받지 않는다: {bad}")
    r = tk("start", "common/req", "--title", "요구사항")
    want(r.rc, 0, f"공통 작업을 시작한다: {r.out[-300:]}")
    want(cap(tg(v.P, "branch", "--show-current").out), "common/req", "브랜치가 바뀐다")
    want(json.loads(read(p(".claude/tasks/common-req/task.json")))["owner"], "김관리", "task.json의 담당")
    want(cap(read(p(".claude/state/status"))).split("\n")[0], "GATE", "새 작업의 상태는 GATE")
    want(cap(read(p(CTX, "task"))), "common/req", "개인 상태의 주인 표시")
    r = script("handoff-check.py", merge=True, cwd=v.P)
    want(r.rc, 0, f"첫 인계가 검사를 통과한다: {r.out[-300:]}")
    has(script("resume-check.py", merge=True, cwd=v.P).out, "다른 것 0개", "첫 인계와 실제가 같다")
    want(tk("start", "common/req").rc != 0, True, "같은 이름의 작업은 다시 만들지 않는다")
    want(pre("쓰기", J({"tool_name": "Write", "tool_input": {"file_path": p("요구사항.md")}, "cwd": v.P, "session_id": "old"})), 2, "작업을 만들기 전에 열어 둔 세션은 쓰지 못한다(새 세션이 시작글을 받기 전)")
    has(start("startup"), "[팀] 작업 common-req(공통 작업)", "시작글 머리에 지금 작업")
    want(pre("쓰기", J({"tool_name": "Write", "tool_input": {"file_path": p("요구사항.md")}, "cwd": v.P, "session_id": "s1"})), 0, "시작글을 받은 세션은 쓴다")
    want(os.path.exists(p(CTX, "owner")), True, "작업 브랜치의 시작글은 ctx를 쓴다")

    # 공통 작업의 쓰기 규칙
    want(wr(p("요구사항.md")), 0, "공통 작업은 요구사항을 쓴다")
    want(wr(p("설계.md")), 2, "요구사항이 main에 없으면 설계는 잠겨 있다"); has(read(t("e")), "관문 ⓪", "관문 ⓪ 안내")
    want(wr(p("backend/app.py")), 2, "공통 작업은 코드를 쓰지 않는다"); has(read(t("e")), "공통 작업에서는", "공통 작업 안내")
    want(wr(p(HANDOFF)), 0, "인계는 쓴다")
    want(wr(p(".claude/state/reports/x.md")), 0, "보고서는 쓴다")
    want(wr(p(".claude/tasks/common-req/task.json")), 2, "task.json은 스크립트만 쓴다")
    want(wr(p(".claude/reviews/x.md")), 2, "검토 결과는 스크립트만 쓴다")
    want(wr(p(".claude/local/_base/state/status")), 2, "다른 작업의 개인 기록은 쓰지 않는다")
    want(rd(p(".claude/local/_base/state/status")), 2, "다른 작업의 개인 기록은 읽지 않는다")
    want(sh_("cat .claude/local/_base/state/status"), 2, "다른 작업의 개인 기록은 cat으로도 읽지 않는다")
    want(sh_("grep x < .claude/local/_base/state/status"), 2, "다른 작업의 개인 기록은 < 로도 읽지 않는다")
    want(pre("쓰기", J({"tool_name": "Write", "tool_input": {"file_path": p("요구사항.md")}, "cwd": v.P, "session_id": "other"})), 2, "다른 작업에서 시작한 세션은 쓰지 않는다")
    for cmd, rc in (("git status", 0), ("git log --oneline -3", 0), ("git diff HEAD", 0), ("git add -A", 0), ("git commit -m x", 0), ("git push -u origin common/req", 0),
                    ("git push", 0), ("git fetch origin", 0), ("git branch -a", 0), ("git restore --staged a.md", 0), (".claude/scripts/task.py list", 0),
                    ("git switch main", 2), ("git checkout -b x", 2), ("git merge origin/main", 2), ("git rebase main", 2), ("git pull", 2), ("git stash", 2),
                    ("git commit --amend -m x", 2), ("git push --force origin common/req", 2), ("git push origin main", 2), ("git push origin :common/req", 2),
                    ("git -c user.name=x commit -m y", 2), ("git branch -D x", 2), ("git branch x", 2), ("git fetch origin main:main", 2), ("git tag v1", 2),
                    ("git worktree add ../w", 2), ("git update-ref refs/heads/main HEAD", 2), ("git config user.name x", 2),
                    (".claude/scripts/task.py finish", 2), ("python3 .claude/scripts/task.py sync", 2), ("python3 -I .claude/scripts/task.py switch main", 2)):
        want(sh_(cmd), rc, f"공통 작업 브랜치의 명령: {cmd}")
    for cmd, rc in (("git diff --output backend/x.py HEAD", 2), ("git log --output=backend/x.py", 2), ("git show --outp backend/x.py HEAD", 2), ("git diff --output 요구사항.md HEAD", 0),
                    ("env git switch main", 2), ("exec git switch main", 2), ("nohup git merge origin/main", 2), ("env FOO=1 git status", 0), ("env FOO=1 true", 0),
                    ("git commit --amen -m x", 2), ("git commit --am", 2), ("git commit -am x", 0), ("git commit -m '--amend 설명'", 0),
                    (f"git -C /tmp --git-dir={v.P}/.git --work-tree={v.P} switch main", 2), (f"GIT_DIR={v.P}/.git git -C /tmp status", 2), (f"env GIT_WORK_TREE={v.P} git status", 2),
                    ("git restore --staged -- a.md", 0), ("mkdir .github", 0), ("rm -rf .github", 0), ("rm -rf .claude", 2), ("git rm -rf .", 2), ("git rm -r docs", 2), ("rm -rf docs", 2),
                    ("git -C docs rm ../요구사항.md", 0), ("git -C docs rm a.md", 2), ("git mv -f 요구사항.md docs/a.md", 2),
                    ("cp .claude/local/_base/state/status /tmp/x", 2), ("tar czf /tmp/x.tgz .claude/local", 2), ("git diff --no-index /dev/null .claude/local/_base/state/status", 2),
                    ("git grep --no-index x", 2), ("git grep --no-index x .claude/", 2), ("git grep x", 0), ("grep -r x .claude/", 2), ("grep -rn x .", 2), ("grep -rn --exclude-dir=local x .", 0),
                    ("grep -rn x docs", 0), ("grep -n x docs/a.md", 0), ("rg -uu x", 2), ("rg x", 0),
                    # 검색어와 옵션 값은 경로가 아니다(거짓 차단이 없어야 한다)
                    ("git grep .claude/local", 0), ("rg .claude/local .claude/scripts", 0), ("grep .claude/local .gitignore", 0), ("echo .claude/local/", 0),
                    ("grep -r -A 2 .claude docs/", 0), ("grep -rn -C 3 . docs/", 0), ("grep -r --exclude-dir local x .", 0), ("git diff --output-indicator-new=+ HEAD", 0),
                    ("git commit -m '.claude/local/ 정리'", 0), ("env -u FOO git status", 0), ("tar czf /tmp/x.tgz --exclude=.claude/local .", 0), ("cp -r docs /tmp/d", 0),
                    # 값을 받는 옵션이 끼어도 저장소를 통째로 뒤지면 막는다
                    ("grep -r -C 2 x", 2), ("grep -r -m 1 x", 2), ("grep -r -e a -e x", 2), ("git grep --no-index -C 2 x", 2), ("git grep --no-index -e a -e x", 2),
                    ("grep x .claude/local/_base/state/status", 2), ("grep -f .claude/local/_base/state/status docs/a.md", 2), ("dd if=.claude/local/_base/state/status of=/tmp/x", 2),
                    ("cp -r .claude /tmp/c", 2), ("tar czf /tmp/x.tgz .claude", 2), ("tar czf /tmp/x.tgz .", 2), ("ls .claude/local", 2),
                    ("env -S 'git switch main'", 2), ("env -P /usr/bin:/bin git switch main", 2), ("env -C docs git switch main", 2), ("git commit -m -m --amend", 2),
                    (f"export GIT_DIR={v.P}/.git", 2), ("git rm :/data/a.csv", 2), ("git rm ://data/a.csv", 2), ("git rm ':(glob)**'", 2),
                    # 통째 복사·묶기는 원본 쪽만 본다(받는 쪽 . 과 푸는 쪽은 읽기가 아니다)
                    ("cp docs/a.md 요구사항.md", 0), ("rsync -a /tmp/somedir/ docs/", 0), ("tar -C . -czf /tmp/x.tgz docs", 0),
                    ("tar czf /tmp/x.tgz --exclude .claude/local .", 0), ("rsync -a --exclude .claude/local . /tmp/d", 0), ("zip -r /tmp/x.zip . -x '.claude/local/*'", 0),
                    ("rsync -a . /tmp/d", 2), ("zip -r /tmp/x.zip .", 2), ("tar -czf /tmp/x.tgz .", 2), ("cp -R . /tmp/d", 2),
                    ("env FOO=1 git grep .claude/local", 0), ("env LANG=C grep .claude/local .gitignore", 0), ("env -uSECRET git status", 0), ("git log -S .claude/local", 0),
                    ("git log --grep=.claude/local", 0), ("git check-ignore .claude/local", 0), ("rg --no-ignore --files docs/", 0), ("git grep -f .claude/local/_base/state/status", 2),
                    # 다른 명령을 대신 돌려 주는 명령은 벗겨서 본다
                    ("timeout 5 git switch main", 2), ("nice git checkout main", 2), ("taskpolicy -b nice -n 15 git switch main", 2), ("bash -c 'git switch main'", 2),
                    ("sh -lc 'git merge origin/main'", 2), ("eval 'git switch main'", 2), ("xargs git switch main", 2), ("xargs -I {} git rebase {}", 2),
                    ("bash -o pipefail -c 'git switch main'", 2), ("bash -euo pipefail -c 'git merge x'", 2), ("stdbuf -o L git switch main", 2), ("xargs -a .claude/local/x cat", 2), ("xargs grep .claude/local", 0),
                    ("bash -euo pipefail -c 'echo hi'", 0), ("eval echo .claude/local", 0), ("bash -c", 0), ("bash -o", 0), ("eval", 0), ("timeout", 0), ("nice -n", 0), ("xargs", 0),
                    ("taskpolicy -b nice -n 15 true", 0), ("timeout 60 git status", 0), ("bash -c 'echo hi'", 0), ("xargs grep x", 0),
                    # find -exec: 읽기만 하는 명령이면 시작 폴더를 쓰기 대상으로 보지 않는다
                    ("find . -name x -exec cat {} +", 0), ("find . -name '*.py' -exec grep -l x {} +", 0), ("find . -name x -exec rm {} +", 2), ("find . -name x -delete", 2),
                    ("find . -name x -exec sed -i s/a/b/ {} +", 2), ("find .env -exec cat {} +", 2),
                    ("rsync -t docs/a.md 요구사항.md", 0), ("rsync -r -t . /tmp/d", 2), ("cp -r -f . /tmp/d", 2), ("ls -x .claude/local", 2), ("env -C .claude/local ls", 2)):
        want(sh_(cmd), rc, f"공통 작업 브랜치의 명령(돌아가는 길): {cmd}")
    for cmd in ("cp /tmp/x.md .", "tar xzf /tmp/p.tgz -C ."):       # 받는 쪽이 저장소 맨 위: 쓰기 규칙으로는 막히지만(공통 작업은 코드를 못 쓴다) 읽기 규칙에 걸리면 안 된다
        want(sh_(cmd), 2, f"공통 작업은 맨 위 폴더에 아무 파일이나 받지 않는다: {cmd}"); hasnt(read(t("e")), ".claude/local", f"받는 쪽은 읽기 검사에 걸리지 않는다: {cmd}")
    out = user("관문 ① 승인", "s1")
    has(out, "공통 작업 브랜치에서는 승인 말을 받지 않습니다", "공통 작업은 승인 말을 받지 않는다")
    has(user("다른 창의 말", "other"), "지금 작업의 세션이 아닙니다", "다른 작업에서 시작한 세션의 말은 기록하지 않는다"); hasnt(read(p(APPROVALS)), "관문 ①", "승인기록에 적히지 않는다")
    r = script("agy-bridge.py", "approve", "관문 ①", merge=True, cwd=v.P)
    want(r.rc, 2, "agy-bridge도 허용 목록 밖의 승인은 받지 않는다")


def sec_팀_작업_흐름():
    A = TEAM["A"]; at(A)
    # 요구사항 PR
    write(p("요구사항.md"), "# 요구사항\n\n- 로그인\n")
    want(hc("요구사항 초안").rc, 0, "공통 작업의 인계 커밋")
    r = tk("finish")
    want(r.rc, 0, f"요구사항 작업을 끝낸다: {r.out[-400:]}")
    want(os.path.exists(p(HANDOFF)), False, "끝내면 인계는 작업 폴더로 간다"); want(os.path.exists(p(".claude/tasks/common-req/handoff/인계.md")), True, "작업 폴더의 인계")
    has(cap(tg(A, "log", "-1", "--format=%B").out), "Harness-Finish: common-req", "끝냄 커밋의 표시")
    want(wr(p("요구사항.md")), 2, "끝낸 작업에는 쓰지 않는다"); has(read(t("e")), "task.py reopen", "다시 열기 안내")
    tg(A, "push", "-q", "-u", "origin", "common/req"); want(merge_pr("common/req"), 0, "요구사항 PR merge")
    r = tk("switch", "main")
    want(r.rc, 0, f"main으로 옮긴다: {r.out[-200:]}"); tg(A, "pull", "-q", "--ff-only")
    has(tk("list").out, "| common-req | - | 김관리 | 없음 | merge됨 |", "목록에 merge된 작업")

    # 팀원 B: 기능 작업
    B = t("B." + str(time.time_ns())); run(["git", "clone", "-q", TEAM["remote"], B], merge=True); TEAM["B"] = B; at(B)
    git("config", "user.name", "이대리"); git("config", "user.email", "b@t")
    write(p(".claude/state/status"), "GATE\n")
    r = tk("start", "feat/login", "--title", "로그인", "--scope", "backend/")
    want(r.rc, 0, f"기능 작업을 시작한다: {r.out[-300:]}"); has(r.out, "설계 확인", "아직 잠긴 것을 알린다")
    has(read(p(APPROVALS)), "| 관문 ⓪ | 승인 | 없음 | main@", "main의 요구사항이 관문 ⓪ 승인으로 옮겨진다")
    want(wr(p("backend/app.py")), 2, "설계가 main에 없으면 코드는 잠겨 있다"); has(read(t("e")), "설계 확인", "설계 확인 안내")
    want(wr(p("frontend/x.js")), 2, "작업 범위 밖"); has(read(t("e")), "작업 범위 밖", "범위 안내")
    want(wr(p("요구사항.md")), 2, "기능 작업은 공유 문서를 쓰지 않는다"); has(read(t("e")), "공통 작업 PR", "공통 PR 안내")
    want(wr(p(".claude/harness.json")), 2, "기능 작업은 하네스 파일을 쓰지 않는다")
    want(wr(p("설계_요약.md")), 2, "기능 작업은 설계 요약을 쓰지 않는다")

    # 관리인 A: 설계 PR(문서 검토가 있어야 끝낸다)
    at(A)
    want(tk("start", "common/design", "--title", "설계").rc, 0, "설계 작업 시작")
    want(wr(p("설계_요약.md")), 0, "요구사항이 main에 있으면 설계를 쓴다")
    write(p("설계.md"), "# 설계\n내용\n"); write(p("설계_프로젝트구조.md"), "# 구조\n"); write(p("설계_요약.md"), "# 설계 요약\n- 로그인: 아이디·비밀번호\n")
    shutil.copy(p(".claude/handoff/_성공기준.md"), p("성공기준.md"))
    want(hc("설계 문서").rc, 0, "설계 문서 커밋")
    r = tk("finish")
    want(r.rc, 1, "문서 검토 없이 끝내지 못한다"); has(r.out, "[실패] C9", "C9: 문서 검토"); has(r.out, "[실패] C10", "C10: [정함]이 남은 성공기준")
    write(p("성공기준.md"), re.sub(r"\[정함\][^\n|]*", "90", read(p("성공기준.md"))))
    rel = review_file("문서", "설계", ONE); findings_table("설계", rel)
    write(p("설계.md"), "# 설계\n내용\n오류 처리 표\n")
    want(hc("문서 검토 반영").rc, 0, "검토 반영 커밋")
    r = tk("finish")
    want(r.rc, 0, f"문서 검토를 반영하면 끝낸다(재확인은 필요 없다): {r.out[-400:]}")
    tg(A, "push", "-q", "-u", "origin", "common/design"); want(merge_pr("common/design", squash=True), 0, "설계 PR squash merge")
    tk("switch", "main"); tg(A, "pull", "-q", "--ff-only")

    # B: main에 맞춘다
    at(B); tg(B, "fetch", "-q", "origin")
    has(start("startup"), "task.py sync", "시작글이 공유 문서 변경을 알린다")
    r = tk("sync")
    want(r.rc, 0, f"main에 맞춘다: {r.out[-300:]}")
    has(read(p(APPROVALS)), "| 설계 확인 | 승인 | " + hashlib.sha256(read(p("설계_요약.md")).encode("utf-8")).hexdigest()[:16] + " | main@", "설계 확인이 지금 요약의 지문으로 옮겨진다")
    has(read(p(APPROVALS)), "| 성공 기준 | 승인 |", "성공 기준 승인도 옮겨진다")
    has(script("resume-check.py", merge=True, cwd=v.P).out, "다른 것 0개", "맞춘 뒤 인계와 실제가 같다")
    want(script("handoff-check.py", merge=True, cwd=v.P).rc, 0, "맞춘 뒤 인계 검사 통과(병합 커밋이 있어도)")
    want(wr(p("backend/app.py")), 0, "설계가 main에 있으면 코드를 쓴다")
    want(wr(p("성공기준.md")), 2, "승인된 성공 기준은 잠긴다")
    for cmd, rc in (("mkdir -p backend", 0), ("mkdir -p frontend", 2), ("rm -rf backend", 0), ("git rm -r backend", 0), ("rm -rf .github", 2), ("git rm -rf .github", 2), ("git rm -rf .", 2),
                    ("git -C .claude rm ../요구사항.md", 2), ("git diff --output 요구사항.md HEAD", 2), ("git diff --output backend/x.patch HEAD", 0)):
        want(sh_(cmd), rc, f"기능 작업 브랜치의 명령(범위 backend/): {cmd}")
    want(tk("sync").rc, 0, "이미 맞췄으면 그대로 둔다")

    # B: 승인 말
    has(user("설계 확인 승인", "s1"), "'설계 확인 승인'은 기록하지 않았습니다", "기능 브랜치는 설계 확인 승인을 받지 않는다")
    has(user("요구가 바뀌었어 로그인 빼", "s1"), "승인을 취소하지 않습니다", "요구 변경은 승인을 취소하지 않는다")
    hasnt(read(p(APPROVALS)), "| 취소 |", "취소 줄이 없다")
    user("관문 ① 승인", "s1")
    want(bool(re.search(r"\| 관문 ① \| 승인 \| [0-9a-f]{16} \| s1 \| 이대리\n", read(p(APPROVALS)))), True, "관문 ① 승인에 승인자 이름이 붙는다")
    want(wr(p("backend/app.py")), 0, "여섯째 칸이 있어도 승인 판정은 그대로다")

    # B: 구현 → 검토 → 고침 → 재확인 → 끝내기
    os.makedirs(p("backend")); write(p("backend/app.py"), "def login(a, b):\n    return a == b\n")
    r = hc("로그인 구현")
    want(r.rc, 0, f"구현 커밋: {r.out[-300:]}")
    want(script_out("changed-files.py"), "- backend/app.py", "바뀐 파일은 내 커밋의 것만(main에서 들어온 것은 뺀다)")
    r = tc()
    has(r.out, "[실패] C7 관문 승인이 없습니다: 관문 ②", "C7: 관문 ②"); has(r.out, "[실패] C8 구현 검토 결과가 없습니다", "C8: 검토 없음")
    has(r.out, "[통과] C4", "C4: 범위 안"); has(r.out, "[통과] C6", "C6: main의 설계와 같다")
    user("관문 ② 승인", "s1")
    rel = review_file("구현", "backend", ONE); findings_table("구현", rel)
    want(hc("구현 검토").rc, 0, "검토 결과 커밋")
    r = tc()
    has(r.out, "[통과] C7", "C7 통과"); has(r.out, "[실패] C8 고친 지적이 있는데 재확인", "C8: 고친 지적은 재확인이 필요하다")
    write(p("backend/app.py"), "def login(a, b):\n    return bool(a) and a == b\n"); want(hc("지적 반영").rc, 0, "지적 반영 커밋")
    rc_ = review_file("재확인", "backend", "지적 1: 고쳐짐\n\n지적 합계: 0\n"); want(hc("재확인").rc, 0, "재확인 커밋")
    has(tc().out, "[실패] C8", "C8: 재확인 요약 줄이 없으면 걸린다")
    write(p(rc_), read(p(rc_)).replace("\n지적 합계: 0", "\n재확인 요약: 고쳐짐 0 · 안 고쳐짐 1 · 알 수 없음 0 · 새 문제 0\n지적 합계: 1")); want(hc("재확인 2").rc, 0, "재확인 2 커밋")
    has(tc().out, "[실패] C8", "C8: 안 고쳐진 지적이 있으면 걸린다")
    write(p(rc_), read(p(rc_)).replace("고쳐짐 0 · 안 고쳐짐 1", "고쳐짐 0 · 안 고쳐짐 0").replace("지적 합계: 1", "지적 합계: 0")); want(hc("재확인 2-1").rc, 0, "재확인 2-1 커밋")
    has(tc().out, "재확인에서 고쳐짐은 0건", "C8: 고쳤다고 한 지적 수만큼 재확인에서 고쳐져야 한다")
    write(p(rc_), read(p(rc_)).replace("고쳐짐 0 · 안 고쳐짐 0", "고쳐짐 1 · 안 고쳐짐 0")); want(hc("재확인 3").rc, 0, "재확인 3 커밋")
    r = tc()
    has(r.out, "[통과] C8", f"C8 통과: {r.out[-300:]}"); want(r.rc, 0, "끝내기 전 검사 통과")
    r = tk("finish")
    want(r.rc, 0, f"기능 작업을 끝낸다: {r.out[-400:]}")
    want(sorted(os.listdir(p(".claude/tasks/feat-login"))), ["handoff", "reviews", "state", "task.json"], "기록이 작업 폴더로 간다")
    want(cap(tg(B, "status", "--porcelain").out), "", "끝낸 뒤 작업 트리가 깨끗하다")
    want(tc(pre_=False).rc, 0, "끝낸 뒤 PR 검사 통과")
    want(wr(p("backend/app.py")), 2, "끝낸 작업에는 쓰지 않는다"); want(sh_("git commit -m x"), 2, "끝낸 작업에는 커밋하지 않는다")
    has(start("startup"), "끝낸 작업입니다", "시작글이 끝낸 작업임을 알린다")

    # 다시 열기 → 검토 뒤 코드 변경
    r = tk("reopen")
    want(r.rc, 0, f"다시 연다: {r.out[-200:]}"); want(os.path.exists(p(HANDOFF)), True, "다시 열면 인계가 돌아온다")
    want(wr(p("backend/app.py")), 0, "다시 열면 쓴다")
    write(p("backend/app.py"), "def login(a, b):\n    return bool(a) and bool(b) and a == b\n"); want(hc("더 고침").rc, 0, "검토 뒤 코드 변경 커밋")
    r = tk("finish")
    want(r.rc, 1, "검토 뒤에 코드를 바꾸면 끝내지 못한다"); has(r.out, "마지막 검토 뒤에 코드를 바꿨습니다", "C8: 검토 뒤 변경")
    rc2 = review_file("재확인", "backend", "지적 1: 고쳐짐\n\n재확인 요약: 고쳐짐 1 · 안 고쳐짐 0 · 알 수 없음 0 · 새 문제 0\n지적 합계: 0\n"); want(hc("재확인 4").rc, 0, "재확인 4 커밋")
    want(tc().rc, 0, "다시 재확인받으면 통과")

    # main이 바뀐다: 설계 요약(코드는 그대로) + 같은 파일(충돌)
    m = t("m." + str(time.time_ns())); run(["git", "clone", "-q", TEAM["remote"], m], merge=True)
    write(os.path.join(m, "설계_요약.md"), "# 설계 요약\n- 로그인: 아이디·비밀번호·OTP\n"); tg(m, "add", "-A"); tg(m, "-c", "user.name=GitHub", "commit", "-qm", "설계 변경"); tg(m, "push", "-q", "origin", "HEAD:main")
    tg(B, "fetch", "-q", "origin")
    has(tc().out, "[실패] C6", "C6: main의 설계가 바뀌면 걸린다")
    r = tk("sync")
    want(r.rc, 0, f"깨끗한 병합: {r.out[-300:]}")
    r = tc()
    want(r.rc, 0, f"병합만 했으면 다시 검토받지 않는다: {r.out[-300:]}"); has(r.out, "[경고] W3", "W3: 검토 뒤 설계 변경은 경고")
    want(wr(p("backend/app.py")), 0, "새 요약의 지문으로 승인이 옮겨져 코드는 열려 있다")
    os.makedirs(os.path.join(m, "backend")); write(os.path.join(m, "backend/app.py"), "def login(a, b):\n    return False\n"); write(os.path.join(m, "설계_요약.md"), "# 설계 요약\n- 로그인: 아이디·비밀번호·OTP·잠금\n"); tg(m, "add", "-A"); tg(m, "-c", "user.name=GitHub", "commit", "-qm", "충돌용"); tg(m, "push", "-q", "origin", "HEAD:main")
    r = tk("sync")
    want(r.rc, 1, "충돌이 나면 멈춘다"); has(r.out, "충돌이 났습니다: backend/app.py", "충돌 파일을 알린다")
    want(script("handoff-commit.py", "x", merge=True, cwd=v.P).rc, 1, "병합 중에는 인계 커밋을 하지 않는다")
    want(wr(p("backend/app.py")), 0, "main의 설계 요약이 함께 바뀐 병합이 충돌로 멈춰도 코드를 고칠 수 있다(충돌을 풀어야 하므로)")
    want(wr(p("설계_요약.md")), 2, "병합 중에도 기능 작업은 설계 요약을 쓰지 않는다")
    want(tk("finish").rc != 0, True, "병합 중에는 끝내지 못한다")
    write(p("backend/app.py"), "def login(a, b):\n    return bool(a) and bool(b) and a == b\n"); tg(B, "add", "backend/app.py"); tg(B, "commit", "-q", "--no-edit")
    r = tk("sync")
    want(r.rc, 0, f"충돌을 푼 뒤 다시 맞춘다: {r.out[-300:]}")
    has(script("resume-check.py", merge=True, cwd=v.P).out, "다른 것 0개", "충돌을 푼 뒤 인계와 실제가 같다")
    r = tc()
    want(r.rc, 1, "충돌을 푼 병합은 검토 뒤 코드 변경으로 본다"); has(r.out, "충돌을 풀었습니다", "C8: 충돌을 푼 병합 커밋을 알린다")
    review_file("재확인", "backend", "지적 1: 고쳐짐\n\n재확인 요약: 고쳐짐 1 · 안 고쳐짐 0 · 알 수 없음 0 · 새 문제 0\n지적 합계: 0\n"); want(hc("재확인 5").rc, 0, "재확인 5 커밋")
    r = tc()
    want(r.rc, 0, f"충돌을 푼 뒤 다시 재확인받으면 통과: {r.out[-300:]}"); hasnt(r.out, "W3", "새 검토가 지금 설계를 봤으면 W3 경고가 없다")

    # 고친 지적을 이미 재확인받은 뒤, PR 수정 요청을 반영하고 받은 재확인은 고쳐짐 수가 지적표의 고침 수보다 적어도 된다
    write(p("backend/app.py"), read(p("backend/app.py")) + "# PR 수정 요청\n"); want(hc("PR 수정 요청").rc, 0, "PR 수정 요청 커밋")
    review_file("재확인", "backend", "재확인 요약: 고쳐짐 0 · 안 고쳐짐 0 · 알 수 없음 0 · 새 문제 0\n지적 합계: 0\n"); want(hc("재확인 5-2").rc, 0, "재확인 5-2 커밋")
    r = tc(); want(r.rc, 0, f"앞에서 고침을 확인받았으면 뒤의 재확인은 남은 것만 없으면 된다: {r.out[-300:]}")

    # 구현 검토가 여럿일 때: 하나도 빠짐없이 지적표가 있어야 하고, 마지막 검토의 대상 밖 변경은 경고로 보인다
    rel = review_file("구현", "LICENSE", "지적 합계: 0\n"); want(hc("좁은 검토").rc, 0, "좁은 검토 커밋")
    r = tc()
    want(r.rc, 1, "지적표 없는 구현 검토가 하나라도 있으면 걸린다"); has(r.out, "지적표가 없습니다", "C8: 모든 구현 검토에 지적표")
    write(p(".claude/state/reports/좁은_지적표.md"), f"검토 결과: {rel}\n\n| 번호 | 문제 | 심각도 | 처리 | 이유 | 원문 위치 |\n|---|---|---|---|---|---|\n"); want(hc("좁은 지적표").rc, 0, "좁은 지적표 커밋")
    r = tc()
    want(r.rc, 0, f"지적표를 갖추면 통과: {r.out[-300:]}"); has(r.out, "[경고] W6", "W6: 마지막 검토의 대상 밖에서 바뀐 파일을 알린다")
    # 지적표에 '고침'이 없어도(PR에서 받은 수정 요청 등) 코드를 고치고 재확인받으면 그 재확인이 마지막 검토다
    write(p("backend/app.py"), read(p("backend/app.py")) + "# 수정 요청 반영\n"); want(hc("수정 요청 반영").rc, 0, "수정 요청 반영 커밋")
    has(tc().out, "마지막 검토 뒤에 코드를 바꿨습니다", "C8: 검토 뒤 변경")
    review_file("재확인", "backend", "재확인 요약: 고쳐짐 0 · 안 고쳐짐 0 · 알 수 없음 0 · 새 문제 0\n지적 합계: 0\n"); want(hc("재확인 6").rc, 0, "재확인 6 커밋")
    r = tc()
    want(r.rc, 0, f"고친 지적이 없는 검토 뒤에도 재확인받으면 통과: {r.out[-300:]}"); hasnt(r.out, "W6", "재확인의 대상이 바뀐 코드를 덮으면 W6이 없다")
    # 실패한 재확인은 뒤에 다른 구현 검토와 빈 재확인이 생겨도 덮이지 않는다
    rel = review_file("구현", "backend", ONE); findings_table("backend3", rel); want(hc("구현 검토 3").rc, 0, "구현 검토 3 커밋")
    has(tc().out, "고친 지적이 있는데 재확인 검토 결과가 없습니다", "C8: 새 구현 검토의 고친 지적은 그 뒤의 재확인이 있어야 한다")
    review_file("재확인", "backend", "재확인 요약: 고쳐짐 0 · 안 고쳐짐 1 · 알 수 없음 0 · 새 문제 0\n지적 합계: 1\n"); want(hc("재확인 7").rc, 0, "재확인 7 커밋")
    has(tc().out, "재확인에서 남은 것이 있습니다", "C8: 실패한 재확인")
    rel = review_file("구현", "LICENSE", "지적 합계: 0\n")
    write(p(".claude/state/reports/좁은2_지적표.md"), f"검토 결과: {rel}\n\n| 번호 | 문제 | 심각도 | 처리 | 이유 | 원문 위치 |\n|---|---|---|---|---|---|\n"); want(hc("좁은 검토 2").rc, 0, "좁은 검토 2 커밋")
    review_file("재확인", "LICENSE", "재확인 요약: 고쳐짐 0 · 안 고쳐짐 0 · 알 수 없음 0 · 새 문제 0\n지적 합계: 0\n"); want(hc("재확인 8").rc, 0, "재확인 8 커밋")
    r = tc()
    want(r.rc, 1, "실패한 재확인 뒤에 지적 없는 구현 검토와 빈 재확인을 더해도 통과하지 못한다"); has(r.out, "고쳤다고 한 지적은 1건인데 재확인에서 고쳐짐은 0건", "C8: 고친 지적마다 그것을 확인한 재확인이 있어야 한다")
    review_file("재확인", ".", "지적 1: 고쳐짐\n\n재확인 요약: 고쳐짐 1 · 안 고쳐짐 0 · 알 수 없음 0 · 새 문제 0\n지적 합계: 0\n"); want(hc("재확인 9").rc, 0, "재확인 9 커밋")
    r = tc()
    want(r.rc, 0, f"고쳐짐을 확인한 재확인이 생기면 통과: {r.out[-300:]}"); hasnt(r.out, "W6", "검토 대상이 저장소 전체(.)면 W6이 없다")

    # 작업 옮기기: 개인 상태가 따라간다
    n = len(lines(read(p(USERLOG))))
    want(tk("start", "feat/signup", "--title", "가입", "--scope", "backend/").rc, 0, "둘째 작업 시작")
    want(os.path.exists(p(USERLOG)), False, "새 작업에는 앞 작업의 사용자지시가 없다")
    want(wr(p("backend/b.py")), 0, "둘째 작업도 코드를 쓴다(설계가 main에 있다)")
    want(tk("switch", "feat/login").rc, 0, "앞 작업으로 돌아간다")
    want(len(lines(read(p(USERLOG)))), n, "돌아오면 사용자지시가 돌아온다"); want(cap(read(p(CTX, "task"))), "feat/login", "개인 상태의 주인 표시가 바뀐다")
    write(p(CTX, "task"), "feat/signup\n")
    want(wr(p("backend/app.py")), 2, "개인 상태가 다른 작업 것이면 쓰지 않는다"); has(read(t("e")), "개인 상태가 다른 작업", "개인 상태 안내")
    write(p(CTX, "task"), "feat/login\n")
    tg(B, "switch", "-q", "feat/signup")
    want(wr(p("backend/app.py")), 2, "task.py 없이 브랜치를 옮기면 쓰지 않는다")
    tg(B, "switch", "-q", "feat/login")
    r = tk("finish")
    want(r.rc, 0, f"마지막으로 끝낸다: {r.out[-300:]}")
    want(tg(B, "push", "-q", "-u", "origin", "feat/login").rc, 0, "기능 브랜치를 올린다")
    has(tk("list").out, "| feat-login | feat/login | 이대리 | backend/ | 끝냄 |", "올린 브랜치는 '이 컴퓨터에만'으로 보이지 않는다")
    has(tk("list").out, "| feat-signup | feat/signup (이 컴퓨터에만) |", "올리지 않은 브랜치는 '이 컴퓨터에만'")


class _Stub:
    """GitHub API 노릇을 하는 작은 서버. 받은 요청을 calls에 남긴다."""
    def __init__(self, answers):
        import http.server, threading
        self.calls, stub = [], self
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def _do(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n).decode("utf-8")) if n else None
                stub.calls.append((self.command, self.path, body))
                code, ans = next((v_ for k, v_ in answers.items() if k in self.path), (404, {}))
                if callable(ans): ans = ans()
                raw = json.dumps(ans).encode("utf-8")
                self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
            do_GET = do_POST = _do
        self.srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
    def close(self): self.srv.shutdown(); self.srv.server_close()
    def statuses(self): return [(pth.rsplit("/", 1)[1], b["state"], b["context"]) for m, pth, b in self.calls if m == "POST" and "/statuses/" in pth]


def _ci_run(ci, event, payload, answers):
    """Actions가 base를 체크아웃한 폴더(ci)에서 team-check.py ci를 돌린다 → (R, 가짜 서버)"""
    st = _Stub(answers); write(t("event.json"), json.dumps(payload)); write(t("summary.md"), "")
    try:
        r = py(os.path.join(ci, ".claude/scripts/team-check.py"), "ci", merge=True, cwd=ci, env={
            "GITHUB_API_URL": st.url, "GITHUB_TOKEN": "x", "GITHUB_REPOSITORY": "o/r", "GITHUB_EVENT_NAME": event, "GITHUB_EVENT_PATH": t("event.json"),
            "GITHUB_STEP_SUMMARY": t("summary.md"), "GITHUB_RUN_ID": "7"})
    finally: st.close()
    return r, st


def sec_팀_PR_검사():
    remote, B = TEAM["remote"], TEAM["B"]
    head = cap(tg(B, "rev-parse", "feat/login").out); other = cap(tg(B, "rev-parse", "feat/signup").out)
    run(["git", "--git-dir", remote, "update-ref", "refs/pull/1/head", head], merge=True)
    tg(B, "push", "-q", "origin", "feat/signup"); run(["git", "--git-dir", remote, "update-ref", "refs/pull/2/head", other], merge=True)
    ci = t("ci." + str(time.time_ns())); run(["git", "clone", "-q", remote, ci], merge=True)     # Actions가 base를 체크아웃한 폴더
    base = cap(tg(ci, "rev-parse", "HEAD").out)
    pr = lambda n, ref, sha, repo="o/r", to="main": {"number": n, "head": {"sha": sha, "ref": ref, "repo": {"full_name": repo}}, "base": {"ref": to}}

    ci_run = lambda event, payload, answers: _ci_run(ci, event, payload, answers)

    ref_ok = {"/git/ref/heads/main": (200, {"object": {"sha": base}}), "/statuses/": (201, {})}
    r, st = ci_run("pull_request_target", {"pull_request": pr(1, "feat/login", head)}, ref_ok)
    want(r.rc, 0, f"CI: 끝낸 기능 PR을 검사한다: {r.out[-400:]}")
    want(st.statuses(), [(head, "success", "harness-team")], "CI: PR 머리 커밋에 통과 상태를 남긴다")
    has((st.calls[-1][2] or {}).get("target_url", ""), "/o/r/actions/runs/7", "CI: 상태에 실행 기록 주소")
    has(read(t("summary.md")), "PR #1 feat/login", "CI: 요약에 PR")
    r, st = ci_run("pull_request_target", {"pull_request": pr(2, "feat/signup", other)}, ref_ok)
    want(st.statuses(), [(other, "failure", "harness-team")], "CI: 끝내지 않은 작업은 실패 상태")
    r, st = ci_run("pull_request_target", {"pull_request": pr(1, "feat/login", head, repo="x/fork")}, ref_ok)
    want(st.statuses(), [(head, "failure", "harness-team")], "CI: 포크에서 온 PR은 받지 않는다"); has(r.out, "받지 않는 PR", "CI: 포크 안내")
    r, st = ci_run("pull_request_target", {"pull_request": pr(1, "feat/login", head, to="dev")}, ref_ok)
    want(st.statuses(), [], "CI: base가 아닌 브랜치로 가는 PR에는 상태를 쓰지 않는다(같은 커밋이 base로 가는 PR에도 걸려 있을 수 있다)")
    r, st = ci_run("pull_request_target", {"pull_request": pr(1, "feat/login", head)}, {"/git/ref/heads/main": (200, {"object": {"sha": "0" * 40}}), "/statuses/": (201, {})})
    want(st.statuses(), [], "CI: 검사하는 동안 base가 바뀌었으면 상태를 쓰지 않는다"); has(r.out, "main가 바뀌었습니다", "CI: base 변경 안내")
    r, st = ci_run("pull_request_target", {"pull_request": pr(1, "feat/login", "1" * 40)}, ref_ok)
    want(st.statuses(), [], "CI: 그사이 새 커밋이 올라온 PR은 건너뛴다")
    r, st = ci_run("pull_request_target", {"pull_request": pr(9, "feat/none", head)}, ref_ok)
    want(r.rc, 1, "CI: 커밋을 받지 못하면 실행이 실패한다"); want(st.statuses(), [(head, "error", "harness-team")], "CI: 오류가 나면 error 상태를 남긴다(옛 통과가 남지 않게)")
    r, st = ci_run("push", {"ref": "refs/heads/main"}, dict(ref_ok, **{"/pulls?": (200, [pr(1, "feat/login", head), pr(2, "feat/signup", other)])}))
    want(sorted(st.statuses()), sorted([(head, "success", "harness-team"), (other, "failure", "harness-team")]), "CI: main에 push되면 열린 PR을 모두 다시 검사한다")
    r, st = ci_run("push", {"ref": "refs/heads/main"}, dict(ref_ok, **{"/pulls?": (200, [])}))
    want(r.rc, 0, "CI: 열린 PR이 없으면 그대로 끝난다")
    r = py(os.path.join(ci, ".claude/scripts/team-check.py"), "ci", merge=True, cwd=ci, env={"GITHUB_API_URL": "http://example.com", "GITHUB_TOKEN": "x", "GITHUB_REPOSITORY": "o/r",
           "GITHUB_EVENT_NAME": "pull_request_target", "GITHUB_EVENT_PATH": t("event.json")})
    want(r.rc, 1, "CI: https가 아닌 API 주소로는 보내지 않는다")

    # PR 검사의 나머지 판정(작업 폴더 B에서 브랜치를 만들어 본다)
    at(B)
    def branch_with(name, files, msg="x"):
        tg(B, "switch", "-q", "-c", name, "origin/main")
        for f, body in files.items():
            os.makedirs(os.path.dirname(p(f)) or v.P, exist_ok=True); write(p(f), body)
        tg(B, "add", "-A", "-f"); tg(B, "-c", "user.name=x", "commit", "-qm", msg)
        r = script("team-check.py", "check", "--base", "origin/main", "--head", "HEAD", "--branch", name, merge=True, cwd=B)
        tg(B, "switch", "-q", "feat/login")
        return r
    r = branch_with("mybranch", {"docs/x.md": "x\n"})
    want(r.rc, 1, "C1: 규칙에 안 맞는 브랜치 이름"); has(r.out, "[실패] C1", "C1 문구")
    r = branch_with("feat/raw", {"backend/x.py": "x\n"})
    has(r.out, "[실패] C1", "C1: task.py로 만들지 않은 브랜치(작업 폴더 없음)")
    r = branch_with("feat/leak", {".claude/handoff/사용자지시.md": "비밀\n", ".claude/tasks/feat-leak/task.json": '{"title":"t","owner":"o","scope":[],"created":"c","finished":"f"}\n'})
    has(r.out, "[실패] C5", "C5: 개인 파일이 커밋에 있으면 걸린다")
    r = branch_with("feat/wide", {"요구사항.md": "# 바꿈\n", ".claude/tasks/feat-wide/task.json": '{"title":"t","owner":"o","scope":["backend/"],"created":"c","finished":"f"}\n', "frontend/a.js": "x\n"})
    has(r.out, "[실패] C3", "C3: 기능 작업이 공유 문서를 바꿈"); has(r.out, "[실패] C4", "C4: 범위 밖 파일"); has(r.out, "[실패] C6", "C6: 설계가 main과 다름")
    r = branch_with("common/code", {"backend/x.py": "x\n", ".claude/tasks/common-code/task.json": '{"title":"t","owner":"o","scope":[],"created":"c","finished":"f"}\n'})
    has(r.out, "[실패] C3", "C3: 공통 작업이 코드를 바꿈")
    r = branch_with("common/owners", {".github/CODEOWNERS": "* @kim-lead\n", ".claude/tasks/common-owners/task.json": '{"title":"t","owner":"o","scope":[],"created":"c","finished":"f"}\n'})
    has(r.out, "[실패] C12", "C12: CODEOWNERS에서 대리 승인자를 뺌"); has(r.out, "[경고] W1", "W1: 설정 파일 변경 경고")
    r = branch_with("common/goal", {"성공기준.md": "# 성공 기준\n- 응답 2초\n", "요구사항.md": "# 요구사항\n- 로그인\n- 가입\n", ".claude/tasks/common-goal/task.json": '{"title":"t","owner":"o","scope":[],"created":"c","finished":"f"}\n'})
    has(r.out, "[경고] W4", "W4: 요구사항만 바꾸고 설계 요약은 그대로"); has(r.out, "[경고] W5", "W5: 성공 기준 변경"); want(r.rc, 0, "경고만 있으면 통과")
    # 병합 방식: merge 커밋으로 들어간 뒤에도 다음 작업이 정상으로 시작한다
    want(merge_pr("feat/login"), 0, "기능 PR merge")
    at(TEAM["A"]); tg(v.P, "pull", "-q", "--ff-only")
    has(tk("list").out, "| feat-login | - | 이대리 | backend/ | merge됨 |", "merge된 기능 작업이 목록에 보인다")
    want(os.path.exists(p(HANDOFF)), False, "main에는 인계가 없다(작업 폴더에만 있다)")
    want(os.path.exists(p(".claude/tasks/feat-login/handoff/인계.md")), True, "main에 작업 기록이 남는다")
    want(tk("start", "feat/login").rc != 0, True, "merge된 작업 이름은 다시 쓰지 않는다")

    # 1인용으로 쓰던 저장소: base에 옛 승인 기록이 있으면 작업을 만들지 않고, 그래도 생긴 브랜치에서는 base에 있던 승인 줄을 세지 않는다
    m2 = t("m2." + str(time.time_ns())); run(["git", "clone", "-q", TEAM["remote"], m2], merge=True)
    os.makedirs(os.path.join(m2, ".claude/handoff"), exist_ok=True); write(os.path.join(m2, APPROVALS), "- 2026-01-01 00:00:00 | 관문 ① | 승인 | 없음 | old\n- 2026-01-01 00:00:00 | 관문 ② | 승인 | 없음 | old\n")
    tg(m2, "add", "-A"); tg(m2, "-c", "user.name=GitHub", "commit", "-qm", "옛 승인 기록"); tg(m2, "push", "-q", "origin", "HEAD:main")
    r = tk("start", "feat/oldap")
    want(r.rc != 0, True, "base에 옛 승인 기록이 있으면 작업을 만들지 않는다"); has(r.out, "1인용 때의 작업 기록", "옛 기록 안내(task.py)")
    tg(v.P, "switch", "-q", "-c", "feat/oldap", "origin/main"); os.makedirs(p(".claude/tasks/feat-oldap")); write(p(".claude/tasks/feat-oldap/task.json"), '{"title":"t","owner":"o","scope":[],"created":"c"}\n')
    tg(v.P, "add", "-A"); tg(v.P, "commit", "-qm", "손으로 만든 작업")
    has(script("team-check.py", "check", "--base", "origin/main", "--head", "HEAD", "--branch", "feat/oldap", "--pre", merge=True, cwd=v.P).out, "[실패] C7 관문 승인이 없습니다: 관문 ①, 관문 ②", "C7: base에 있던 승인 줄은 세지 않는다")
    tg(v.P, "switch", "-q", "main"); tg(m2, "rm", "-q", APPROVALS); tg(m2, "-c", "user.name=GitHub", "commit", "-qm", "옛 승인 기록 지움"); tg(m2, "push", "-q", "origin", "HEAD:main"); tg(v.P, "pull", "-q", "--ff-only")

    # 도중 실패: 커밋이 실패하면(커밋 훅 등) 하기 전으로 되돌린다
    hookf = p(".git/hooks/pre-commit")
    def fail_hook(on):
        if on:
            os.makedirs(os.path.dirname(hookf), exist_ok=True); write(hookf, "#!/usr/bin/env python3\nimport sys\nsys.exit(1)\n"); os.chmod(hookf, 0o755)
        elif os.path.exists(hookf): os.remove(hookf)
    sha0 = cap(tg(v.P, "rev-parse", "HEAD").out); tg(v.P, "switch", "-q", "--detach"); write(p(USERLOG), "남아야 하는 말\n"); fail_hook(True)
    r = tk("start", "feat/failstart")
    want(r.rc != 0, True, "커밋이 실패하면 작업을 만들지 않는다")
    want(tg(v.P, "show-ref", "--verify", "-q", "refs/heads/feat/failstart").rc != 0, True, "만들다 만 브랜치를 지운다")
    want(cap(tg(v.P, "rev-parse", "HEAD").out), sha0, "브랜치가 아닌 자리에서 시작했어도 그 커밋으로 돌아간다"); want(cap(tg(v.P, "branch", "--show-current").out), "", "브랜치가 아닌 자리 그대로")
    want(read(p(USERLOG)), "남아야 하는 말\n", "치워 둔 개인 기록이 돌아온다")
    fail_hook(False); os.remove(p(USERLOG)); tg(v.P, "switch", "-q", "main")
    want(tk("start", "common/cfg").rc, 0, "설정 작업 시작")
    append(p(".gitignore"), "# 시험\n"); want(hc("설정").rc, 0, "설정 커밋")
    fail_hook(True)
    r = tk("finish")
    want(r.rc != 0, True, "끝냄 커밋이 실패하면 끝내지 않는다"); has(r.out, "끝내기 전으로 되돌렸습니다", "되돌렸다고 알린다")
    want(os.path.exists(p(HANDOFF)), True, "실패한 끝내기 뒤에도 인계가 제자리에 있다"); want("finished" in json.loads(read(p(".claude/tasks/common-cfg/task.json"))), False, "task.json에 끝냄 표시가 남지 않는다")
    want(cap(tg(v.P, "status", "--porcelain").out), "", "실패한 끝내기 뒤 작업 트리가 깨끗하다")
    fail_hook(False)
    r = tk("finish")
    want(r.rc, 0, f"커밋이 되면 끝낸다: {r.out[-300:]}"); has(r.out, "[경고] W1", "설정 파일 변경은 경고로 보인다")


def sec_팀_develop_구조():
    """base를 develop으로, release를 main으로 둔 팀(작업은 develop에 모으고 main으로는 출시 PR만 간다)"""
    fresh()
    HJ = p(".claude/harness.json")
    setv = lambda **kw: json_edit(HJ, lambda c: c.update(team=dict({"base": "develop", "maintainer": "kim-lead", "deputy": "lee-dep"}, **kw)))
    shutil.copy(os.path.join(SRC, ".claude/handoff/_성공기준.md"), p(".claude/handoff"))
    git("branch", "-M", "main"); git("config", "user.name", "김관리"); git("config", "user.email", "a@t")
    # 설정 검사
    setv(release="develop")
    r = script("setup.py", "--check", merge=True)
    want(r.rc, 1, "release가 base와 같으면 걸린다"); has(r.out, "team.release는 team.base와 다른 브랜치", "같은 브랜치 안내")
    for val in ("rel ease", "", 5, ["main"]):
        setv(release=val)
        r = script("setup.py", "--check", merge=True)
        want(r.rc, 1, f"release가 {json.dumps(val)}이면 걸린다"); has(r.out, "team.release에 출시 브랜치 이름", f"release {json.dumps(val)} 안내")
    setv(release=None)
    hasnt(script("setup.py", "--check", merge=True).out, "team.release", "release가 null이면 없는 것으로 본다")
    setv()
    r = script("setup.py", merge=True)
    want(r.rc, 0, f"release 없이 base만 develop: setup.py가 돈다: {r.out[-300:]}")
    WF = p(".github/workflows/harness-team.yml")
    has(read(WF), "    branches: [develop]\n  push:\n    branches: [develop]\n", "release가 없으면 워크플로는 base로 가는 PR만 본다")
    hasnt(r.out, "harness-team-release", "release가 없으면 출시 안내가 없다")
    setv(release="main")
    r = script("setup.py", "--check", merge=True)
    want(r.rc, 1, "release를 더했는데 워크플로가 옛것이면 걸린다"); has(r.out, "team.base나 team.release를 바꿨으면", "워크플로를 다시 만들라는 안내")
    os.remove(WF)
    r = script("setup.py", merge=True)
    want(r.rc, 0, f"release를 더하고 setup.py를 다시 돌린다: {r.out[-300:]}")
    has(read(WF), "    branches: [develop, main]\n  push:\n    branches: [develop]\n", "워크플로는 base와 release로 가는 PR에서 돈다(push는 base만)")
    has(read(WF), "          ref: develop\n", "워크플로는 base(develop)의 스크립트로 돈다")
    has(r.out, "필수 상태 검사에 harness-team-release", "출시 브랜치 보호 안내"); has(r.out, "Create a merge commit", "출시 PR의 병합 방식 안내")
    has(r.out, "develop 브랜치 보호", "base 보호 안내는 develop으로 나온다"); has(r.out, "기본 브랜치", "기본 브랜치를 base로 두라는 안내")
    want(script("setup.py", "--check", merge=True).rc, 0, "만든 뒤에는 --check 통과")
    commit("하네스 설치(팀 방식, develop 구조)")
    remote = t("remote-dev." + str(time.time_ns()) + ".git")
    run(["git", "init", "-q", "--bare", "-b", "develop", remote], merge=True)
    git("remote", "add", "origin", remote); git("branch", "develop")
    want(tg(v.P, "push", "-q", "-u", "origin", "main").rc, 0, "main을 올린다"); want(tg(v.P, "push", "-q", "origin", "develop").rc, 0, "develop을 올린다")

    # 출시 브랜치(main)와 base(develop)에서는 쓰지 못한다
    want(wr(p("docs/x.md")), 2, "출시 브랜치(main)에서는 쓰지 않는다"); has(read(t("e")), "이 브랜치는 작업이 아닙니다(main)", "출시 브랜치 안내")
    want(sh_("git commit --allow-empty -m x"), 2, "출시 브랜치에서는 커밋하지 않는다")
    git("switch", "-q", "develop"); tg(v.P, "branch", "-q", "-u", "origin/develop")
    want(wr(p("docs/x.md")), 2, "base(develop)에서는 쓰지 않는다"); has(read(t("e")), "develop에서는 작업하지 않습니다", "base 안내")

    # 작업은 develop에서 갈라지고 develop의 승인 상태를 받는다
    r = tk("start", "common/req", "--title", "요구사항")
    want(r.rc, 0, f"공통 작업을 시작한다: {r.out[-300:]}")
    want(cap(tg(v.P, "merge-base", "HEAD", "origin/develop").out), cap(tg(v.P, "rev-parse", "origin/develop").out), "작업 브랜치는 develop에서 갈라진다")
    write(p("요구사항.md"), "# 요구사항\n\n- 로그인\n")
    want(hc("요구사항 초안").rc, 0, "공통 작업의 인계 커밋")
    r = tk("finish")
    want(r.rc, 0, f"요구사항 작업을 끝낸다(끝내기 전 검사가 develop을 기준으로 돈다): {r.out[-400:]}")
    tg(v.P, "push", "-q", "-u", "origin", "common/req"); want(merge_pr("common/req", to="develop", remote=remote), 0, "요구사항 PR을 develop에 merge")
    r = tk("switch", "develop")
    want(r.rc, 0, f"develop으로 옮긴다: {r.out[-200:]}"); tg(v.P, "pull", "-q", "--ff-only")
    want(cap(tg(v.P, "rev-parse", "origin/main:요구사항.md").out) == cap(tg(v.P, "rev-parse", "origin/develop:요구사항.md").out), False, "develop에 들어간 것은 main에 아직 없다")
    r = tk("start", "feat/login", "--title", "로그인")
    want(r.rc, 0, f"기능 작업을 시작한다: {r.out[-300:]}")
    has(read(p(APPROVALS)), "| 관문 ⓪ | 승인 | 없음 | develop@", "develop의 요구사항이 관문 ⓪ 승인으로 옮겨진다(표시도 develop)")
    want(wr(p("backend/app.py")), 2, "설계가 develop에 없으면 코드는 잠겨 있다"); has(read(t("e")), "설계가 아직 develop에 없거나", "설계 확인 안내가 develop을 말한다")
    has(start("startup"), "develop의 변경을 받는 일은", "시작글이 develop을 말한다")
    try: os.remove(p(CTX, "owner"))
    except OSError: pass
    tg(v.P, "push", "-q", "-u", "origin", "feat/login")

    # PR 검사: 출시 PR(→ main)은 develop에서 올린 것만 통과한다. 상태 이름은 harness-team-release
    feat = cap(tg(v.P, "rev-parse", "feat/login").out); dev = cap(tg(v.P, "rev-parse", "origin/develop").out)
    run(["git", "--git-dir", remote, "update-ref", "refs/pull/4/head", feat], merge=True)
    ci = t("ci-dev." + str(time.time_ns())); run(["git", "clone", "-q", remote, ci], merge=True)     # Actions가 base(develop)를 체크아웃한 폴더
    want(cap(tg(ci, "branch", "--show-current").out), "develop", "CI는 develop을 체크아웃한다")
    pr = lambda n, ref, sha, to, repo="o/r": {"number": n, "head": {"sha": sha, "ref": ref, "repo": {"full_name": repo}}, "base": {"ref": to}}
    ans = {"/git/ref/heads/develop": (200, {"object": {"sha": dev}}), "/statuses/": (201, {})}
    r, st = _ci_run(ci, "pull_request_target", {"pull_request": pr(1, "develop", dev, "main")}, ans)
    want(r.rc, 0, f"CI: 출시 PR을 본다: {r.out[-300:]}")
    want(st.statuses(), [(dev, "success", "harness-team-release")], "CI: develop → main PR은 통과(harness-team-release)")
    has((st.calls[-1][2] or {}).get("description", ""), "Create a merge commit", "CI: 통과 표시에 병합 방식 안내"); has(read(t("summary.md")), "출시 PR 통과", "CI: 요약에 출시 PR")
    r, st = _ci_run(ci, "pull_request_target", {"pull_request": pr(2, "feat/login", feat, "main")}, ans)
    want(st.statuses(), [(feat, "failure", "harness-team-release")], "CI: 작업 브랜치 → main PR은 실패(harness-team은 건드리지 않는다)")
    has((st.calls[-1][2] or {}).get("description", ""), "대상 브랜치를 develop로 바꾸세요", "CI: 대상 브랜치를 바꾸라는 안내")
    r, st = _ci_run(ci, "pull_request_target", {"pull_request": pr(3, "develop", dev, "main", repo="x/fork")}, ans)
    want(st.statuses(), [(dev, "failure", "harness-team-release")], "CI: 포크의 develop에서 온 출시 PR은 받지 않는다")
    r, st = _ci_run(ci, "pull_request_target", {"pull_request": pr(4, "feat/login", feat, "develop")}, ans)
    want(st.statuses(), [(feat, "failure", "harness-team")], "CI: 작업 브랜치 → develop PR은 평소 검사를 받는다(끝내지 않아 실패, 상태 이름은 harness-team)")
    r, st = _ci_run(ci, "pull_request_target", {"pull_request": pr(5, "feat/login", feat, "staging")}, ans)
    want(st.statuses(), [], "CI: base도 release도 아닌 브랜치로 가는 PR에는 상태를 쓰지 않는다")
    r, st = _ci_run(ci, "push", {"ref": "refs/heads/develop"}, dict(ans, **{"/pulls?": (200, [pr(4, "feat/login", feat, "develop")])}))
    want(st.statuses(), [(feat, "failure", "harness-team")], "CI: develop에 push되면 열린 PR을 다시 검사한다")
    has(next((pth for m, pth, b in st.calls if "/pulls?" in pth), ""), "base=develop", "CI: 다시 검사할 PR은 develop으로 가는 것만 찾는다")
    json_edit(os.path.join(ci, ".claude/harness.json"), lambda c: c["team"].pop("release"))
    r, st = _ci_run(ci, "pull_request_target", {"pull_request": pr(1, "develop", dev, "main")}, ans)
    want(st.statuses(), [], "CI: release를 적지 않은 팀에서는 main으로 가는 PR을 보지 않는다(상태를 쓰지 않는다)")


ht.SECTIONS[:] = [
    ("팀: 설정과 보호 훅", sec_팀_설정과_보호, None),
    ("팀: 작업 흐름", sec_팀_작업_흐름, "팀: 설정과 보호 훅"),
    ("팀: PR 검사", sec_팀_PR_검사, "팀: 작업 흐름"),
    ("팀: develop 구조", sec_팀_develop_구조, None),
]

if __name__ == "__main__":
    ht.main()
