# claude-code-harness-team

**[claude-code-harness](https://github.com/Paplani/claude-code-harness)(1인용) 위에 얹어, 여러 명이 브랜치를 나눠 함께 쓰게 하는 팀 부가 기능**

1인용 하네스는 한 사람이 한 프로젝트를 끝까지 끌고 가도록 만든 것입니다. 이 저장소는 그 위에 "브랜치 하나가 작업 하나, 요구사항과 설계는 관리인이 승인한 PR로만 main에 들어간다"는 팀 규칙을 더합니다. 작업 브랜치 안에서는 1인용 하네스가 그대로 돕니다.

```mermaid
flowchart LR
    R["요구사항 PR<br/>common/…"] --> D["설계 PR<br/>common/…"] --> F1["기능 PR<br/>feat/login"] & F2["기능 PR<br/>feat/signup"]
    F1 & F2 --> M(["main"])
    A{"관리인 승인<br/>+ harness-team 검사"} -.-> R & D & F1 & F2
```

## 설치

먼저 프로젝트에 [1인용 하네스](https://github.com/Paplani/claude-code-harness) v9.1 이상이 들어 있어야 합니다. Python 3.9 이상, Git 2.38 이상이 필요합니다.

```bash
git clone https://github.com/Paplani/claude-code-harness-team.git
python3 claude-code-harness-team/install.py <내 프로젝트 폴더>
```

`install.py`는 팀용 파일 7개를 프로젝트의 `.claude/` 아래에 복사하고, `CLAUDE.md`에 팀 방식 절을, `.claude/settings.json`의 허용 목록에 `task.py list`를, `.gitignore`에 `.claude/local/`을 넣습니다. 1인용 하네스의 파일은 바꾸지 않습니다. 다시 실행하면 새 판으로 덮어쓰고, `--check`는 얹힌 상태를 보기만 하고, `--remove`는 떼어 냅니다.

얹기만 해서는 아무것도 달라지지 않습니다. `harness.json`에 `team` 절을 적어야 팀 방식이 켜집니다. 팀원은 따로 설치하지 않습니다. 얹은 파일이 프로젝트 저장소에 커밋되므로 clone 하면 함께 옵니다.

## 역할

| 역할 | 누구 | 하는 일 | 승인하는 것 |
|---|---|---|---|
| 관리인 | `team.maintainer`에 적은 한 명 | 팀 설정과 브랜치 보호, PR에서 작업 기록과 검토 결과 확인 | 다른 사람이 올린 모든 PR |
| 대리 승인자 | `team.deputy`에 적은 한 명(관리인과 다른 사람) | 평소에는 팀원과 같음 | 관리인이 올린 PR. 관리인이 없을 때는 다른 팀원의 PR도 |
| 팀원 | 작업 브랜치마다 담당 한 명 | 자기 브랜치에서 개발, 독립 검토, PR 올리기 | 자기 기능 브랜치의 관문 ①·② (채팅으로) |

관리인과 대리 승인자도 자기 작업을 할 때는 팀원과 똑같이 작업 브랜치에서 일하고 PR을 올립니다. 승인받은 PR의 merge 버튼은 올린 사람이 눌러도 됩니다.

## 처음 한 번 (관리인)

1. `.claude/harness.json`에 `team` 절을 적습니다.
   ```json
   "team": { "base": "main", "maintainer": "관리인-GitHub-로그인", "deputy": "대리승인자-GitHub-로그인" }
   ```
2. `.claude/scripts/setup.py`를 실행합니다. `.github/CODEOWNERS`와 PR 검사 워크플로(`.github/workflows/harness-team.yml`)가 만들어집니다. 커밋해 main에 올립니다.
3. GitHub에서 main 브랜치 보호를 겁니다. `setup.py`가 켤 항목을 보여 줍니다(목록은 아래 [브랜치](#브랜치)).
4. 팀원을 저장소의 협업자(Collaborator)로 초대합니다. 작업 브랜치를 이 저장소에 push 해야 하기 때문입니다.
5. 그 뒤에 요구사항 PR, 설계 PR 순으로 올립니다.

1인용으로 쓰던 저장소라면 main에 남은 인계·승인 기록·검토 결과를 먼저 치웁니다(`setup.py --check`가 알려 줍니다). 남아 있으면 옛 승인이 모든 작업 브랜치에 들어오기 때문입니다.

## 처음 한 번 (팀원)

1. 관리인의 초대를 수락하고 프로젝트 저장소를 `git clone` 합니다. 하네스와 팀 파일은 저장소 안에 들어 있어 따로 설치하지 않습니다. 컴퓨터에는 Claude Code, Python 3.9 이상, Git 2.38 이상이 있어야 합니다.
2. `git config user.name "내 이름"`을 확인합니다. 작업의 담당과 관문 승인 줄에 이 이름이 적힙니다.
3. `.claude/scripts/task.py list`로 진행 중인 작업을 봅니다.
4. `.claude/scripts/task.py start feat/<이름>`으로 내 작업을 만든 뒤, 그 폴더에서 Claude 세션을 시작합니다. `main`에서는 세션이 파일을 쓰지 못하므로 작업을 먼저 만듭니다.

## 작업할 때 (팀원)

터미널에서, 그 폴더의 Claude 세션을 끝낸 상태로 실행합니다.

| 할 일 | 명령 |
|---|---|
| 작업 시작 | `.claude/scripts/task.py start feat/<이름> [--scope 폴더/]` → Claude 세션 시작 |
| main의 변경 받기 | `task.py sync` |
| 다른 작업으로 옮기기 | `task.py switch <브랜치>` (사용자 발언 기록 같은 개인 기록이 작업별로 따라옵니다) |
| 끝내고 PR 올리기 | `task.py finish` → `git push -u origin <브랜치>` → GitHub에서 PR |
| PR에서 고칠 것이 나옴 | `task.py reopen` → 고침 → `task.py finish` → `git push --force-with-lease origin <브랜치>` |
| 작업 목록 | `task.py list` |

## 브랜치

기본은 GitHub Flow입니다. 오래 사는 브랜치는 `main` 하나이고, 나머지는 작업 하나를 위해 만들었다가 PR이 merge되면 끝나는 작업 브랜치입니다. `develop`을 두고 싶은 팀은 아래 [develop 구조](#develop-구조-선택)를 고를 수 있습니다.

| 브랜치 | 담는 것 | 바꿀 수 있는 것 | main에 들어가는 길 |
|---|---|---|---|
| `main` | 승인된 것 | 직접 쓰지 않습니다 | |
| `common/<이름>` | 요구사항·설계·설정 변경 하나 | 요구사항·설계 문서, 하네스 파일, `.github/` | PR → `harness-team` 검사 → 관리인 승인 |
| `feat/<이름>` | 기능 하나 | 앱 코드(범위를 적었으면 그 안만) | PR → `harness-team` 검사 → 관리인 승인 |

```mermaid
gitGraph
    commit id: "하네스 설정"
    branch common/req
    commit id: "요구사항"
    checkout main
    merge common/req
    branch common/design
    commit id: "설계"
    checkout main
    merge common/design
    branch feat/login
    commit id: "로그인"
    checkout main
    branch feat/signup
    commit id: "가입"
    checkout main
    merge feat/login
    checkout feat/signup
    merge main id: "task.py sync"
    commit id: "가입 마무리"
    checkout main
    merge feat/signup
```

- **브랜치 하나가 작업 하나이고 담당은 한 명입니다.** 이름은 `feat/` 또는 `common/` 뒤에 영문 소문자·숫자·`-`·`_`로 40자까지 적습니다. 한 번 쓴 이름은 다시 쓰지 않습니다.
- **순서가 있습니다.** 요구사항 PR이 먼저, 그다음 설계 PR, 그 뒤에 기능 브랜치들이 동시에 갑니다. 설계가 main에 들어오기 전에는 기능 브랜치에서 코드를 쓸 수 없습니다.
- **main에 있는 것이 승인된 것입니다.** 관리인이 승인한 PR로만 main에 들어갑니다. 관리인이 올린 PR은 대리 승인자가 승인합니다. 기능 브랜치 안의 관문 ①·②는 작업자 본인이 채팅으로 승인합니다.
- **main의 변경은 `task.py sync`로 받습니다.** main을 작업 브랜치에 merge 합니다(rebase는 쓰지 않습니다). 도중에 설계가 바뀌면 열려 있는 기능 브랜치는 `sync`를 해야 PR 검사를 통과합니다.
- **PR은 Squash 또는 Merge commit으로 합칩니다.** Rebase and merge는 끕니다. 고쳐서 다시 올릴 때는 `task.py reopen` → 고침 → `task.py finish` 뒤에 `git push --force-with-lease`를 씁니다(`git pull`은 하지 않습니다).
- **브랜치는 사람이 터미널에서 `task.py`로 다룹니다.** Claude 세션은 브랜치를 만들거나 옮기거나 합치지 못하고(훅이 막습니다), 커밋과 지금 브랜치의 push만 합니다.
- **작업 브랜치 안은 1인용과 같습니다.** 인계·결정·독립 검토·관문을 그대로 씁니다. 작업을 끝내면 그 기록이 `.claude/tasks/<작업>/`으로 옮겨져 PR에서 관리인이 볼 수 있고, 브랜치끼리 기록 파일이 충돌하지 않습니다.

**main 브랜치 보호에 켤 것** (`setup.py`가 같은 목록을 보여 줍니다): PR 필수, 승인 1명 이상, 코드 소유자 검토 필수, 새 커밋이 오면 지난 승인 무효, 필수 상태 검사 `harness-team`, 관리자도 예외 없음, 병합은 Squash와 Merge commit만.

### develop 구조 (선택)

작업을 `develop`에 모으고 `main`으로는 출시할 때만 올리는 구조입니다. `main`이 배포 서버에 물려 있거나, 팀이 `main` / `develop` / `feature` 세 단을 쓰기로 했을 때 고릅니다. `harness.json`에 이렇게 적습니다.

```json
"team": { "base": "develop", "release": "main", "maintainer": "…", "deputy": "…" }
```

```mermaid
gitGraph
    commit id: "하네스 설정"
    branch develop
    branch common/req
    commit id: "요구사항"
    checkout develop
    merge common/req
    branch feat/login
    commit id: "로그인"
    checkout develop
    merge feat/login
    checkout main
    merge develop id: "출시 1"
    checkout develop
    branch feat/signup
    commit id: "가입"
    checkout develop
    merge feat/signup
    checkout main
    merge develop id: "출시 2"
```

| | 한 단 (기본) | develop 구조 |
|---|---|---|
| 작업 브랜치가 갈라지고 합쳐지는 곳 | `main` | `develop` |
| "승인된 것"이 있는 곳 | `main` | `develop` |
| `main`에 들어가는 것 | 작업 PR | `develop`에서 올린 출시 PR만 |
| PR 검사 | `harness-team` | 작업 PR은 `harness-team`, 출시 PR은 `harness-team-release` |

- **위의 규칙은 그대로이고 "main" 자리가 "develop"이 됩니다.** `task.py`, 훅, PR 검사가 모두 `develop`을 기준으로 돕니다.
- **`main`으로는 `develop`에서 올린 PR만 받습니다.** 작업 브랜치에서 `main`으로 PR을 열면 `harness-team-release` 검사가 실패로 표시됩니다. PR의 대상 브랜치를 `develop`으로 바꾸면 됩니다.
- **출시 PR은 Create a merge commit으로 합칩니다.** Squash로 합치면 `main`과 `develop`의 이력이 갈라져 다음 출시 PR에서 충돌이 납니다.
- **`main`을 직접 고치는 급한 수정(hotfix)은 두지 않습니다.** 고칠 것은 `develop`에서 작업 브랜치로 고친 뒤 다시 출시합니다.

처음 한 번에서 달라지는 것은 세 가지입니다. 팀 설정을 `main`에 올린 뒤 `develop`을 만들어 저장소의 기본 브랜치로 바꾸고, 위의 브랜치 보호를 `develop`에 걸고, `main`에도 보호를 겁니다(PR 필수, 승인 1명 이상, 코드 소유자 검토 필수, 관리자도 예외 없음, 필수 상태 검사 `harness-team-release`). `setup.py`가 같은 내용을 보여 줍니다.

## 무엇을 막나

세 겹으로 지킵니다. 내 컴퓨터의 훅, PR 검사, GitHub의 브랜치 보호입니다(그림은 아래 [구성과 설계](#구성과-설계)).

| 대상 | 동작 |
|---|---|
| main, 끝낸 작업, `task.py` 없이 옮긴 브랜치에서의 쓰기·커밋 | **막음** (사용자 발언도 기록하지 않고 알림) |
| 기능 작업의 요구사항·설계·하네스 파일 쓰기, 공통 작업의 코드 쓰기 | **막음** |
| 작업 범위(`--scope`) 밖 쓰기 | **막음** |
| 세션의 `git switch`·`checkout`·`merge`·`rebase`·`pull`·`commit --amend`, 다른 브랜치 push, `task.py`(`list` 제외) | **막음** (사용자가 터미널에서) |
| 쉬는 작업의 개인 기록(`.claude/local/`) 읽기·쓰기 | **막음** |
| 기능 브랜치의 `설계 확인 승인`, 공통 브랜치의 승인 말, `요구가 바뀌었어` | 기록하지 않고 **알림** (PR 승인으로 합니다) |

**PR 검사 (`harness-team`)** 는 main으로 가는 PR에서만, main의 스크립트로 돌며 PR의 코드는 실행하지 않습니다. 브랜치 이름과 작업 종류에 맞는 파일만 바꿨는지, 적어 둔 범위 안인지, 관문 ①·② 승인과 독립 검토가 있는지, 지적이 모두 처리됐는지, 마지막 검토 뒤에 코드를 바꾸지 않았는지, 개인 기록이 커밋에 섞이지 않았는지를 봅니다. `task.py finish`가 같은 검사를 미리 돌려 줍니다.

> [!NOTE]
> 누가 승인했는지는 하네스가 아니라 GitHub의 브랜치 보호와 CODEOWNERS가 강제합니다. 브랜치 보호를 쓸 수 없는 저장소에서는 검사가 표시로만 남습니다(권고 방식). GitHub 무료 요금제의 비공개 저장소가 여기에 해당합니다(공개 저장소나 Pro·Team 요금제에서는 걸 수 있습니다). 이때는 "관리인이 승인한 PR만, 검사가 초록일 때 merge 한다"를 팀 규칙으로 정해 지킵니다.

## 문제가 생겼을 때

| 보이는 글 | 할 일 |
|---|---|
| `main에서는 작업하지 않습니다` | 터미널에서 `.claude/scripts/task.py start feat/<이름>`으로 작업을 만든 뒤 세션을 시작합니다 |
| `이 세션은 지금 작업의 세션이 아닙니다` | 세션을 연 채 작업이 바뀌었습니다. 세션을 끝내고 새로 시작합니다 |
| `이 폴더에서 Claude 세션이 돌고 있습니다` | `task.py`는 그 폴더의 세션을 끝낸 뒤에 실행합니다(`list`는 언제나 됩니다) |
| `설계가 아직 main에 없거나 … 바뀌었습니다` | 설계 PR이 merge된 뒤 `task.py sync`를 실행합니다 |
| PR 검사 `C6` 실패 | main의 설계가 바뀌었습니다. `task.py reopen` → `sync` → `finish` 순으로 다시 올립니다 |
| PR 검사 `C8` 실패 | 검토 뒤에 코드를 바꿨거나, 고친 지적의 재확인이 없거나, 지적표가 없는 구현 검토가 있습니다. 지적표를 채우고 `claude-review.py`로 재확인 검토를 받습니다 |
| `main에 1인용 때의 작업 기록이 남아 있습니다` | 관리인이 main에서 남길 기록은 `.claude/tasks/solo/`로 옮기고 나머지는 지워 커밋합니다 |
| `다른 작업의 개인 기록(.claude/local/)이 함께 읽힙니다` | `grep -r`에 `--exclude-dir=local`을 붙이거나 폴더를 좁힙니다 |
| `팀 부가 기능 … 설치돼 있지 않습니다` | `harness.json`에 `team` 절이 있는데 이 부가 기능이 없습니다. `install.py`로 다시 얹습니다. 그때까지 쓰기·커밋·기록이 멈춥니다 |
| `부가 기능 파일 … 읽지 못했습니다` | 팀 파일이 깨졌거나 일부가 빠졌습니다. `install.py`로 다시 얹습니다. 그때까지 쓰기·커밋·기록이 멈춥니다 |
| `harness.json을 읽지 못해 부가 기능이 켜져 있는지 알 수 없습니다` | `harness.json`의 문법이 틀렸습니다. 고치고 `setup.py --check`로 확인합니다. 그때까지 쓰기·커밋·기록이 멈춥니다 |
| `team 절의 모양이 틀렸습니다` | `team` 절을 `{ "base": …, "maintainer": …, "deputy": … }` 꼴로 고치고 `setup.py --check`로 확인합니다. 그때까지 쓰기·커밋·기록이 멈춥니다 |

## 구성과 설계

```mermaid
flowchart LR
    S["Claude 세션"] --> H{{"① 훅"}} --> B["작업 브랜치"] -->|"push"| C{{"② PR 검사"}} --> P{{"③ 브랜치 보호"}} --> M(["main"])
    M -.->|"task.py sync"| B
```

①은 각자의 컴퓨터에서, ②와 ③은 GitHub에서 돕니다. 브랜치를 만들고 옮기고 끝내는 일은 사용자가 터미널에서 `task.py`로 합니다.

| 겹 | 어디서 도나 | 무엇을 보나 | 믿을 수 있는 정도 |
|---|---|---|---|
| ① 훅 | 각자의 컴퓨터, 세션이 도구를 쓸 때마다 | 작업 종류·범위 밖 쓰기, 세션의 브랜치 이동, 쓸 수 없는 상태의 쓰기 | 세션의 실수를 막습니다. 각자 끌 수 있어 최종 판정은 아닙니다 |
| ② PR 검사 | GitHub Actions, main으로 가는 PR마다 | 파일 규칙, 관문 승인, 독립 검토, 지적 처리, 검토 뒤 코드 변경 | main에 있는 스크립트로 돌고 PR의 코드는 실행하지 않습니다 |
| ③ 브랜치 보호 | GitHub 설정, merge 할 때 | 관리인(또는 대리 승인자)의 승인, 검사 통과 | 누가 승인했는지는 여기서만 강제합니다 |

**이렇게 만든 이유**

- **승인자를 파일에 적지 않고 GitHub의 PR 승인에 맡깁니다.** 파일에 적은 이름은 누구나 고칠 수 있어서, "누가 승인했는가"를 강제할 수 있는 곳은 브랜치 보호뿐입니다. 그래서 "main에 있는 것이 승인된 것"으로 정했습니다.
- **작업 중에는 기록 파일의 자리를 바꾸지 않습니다.** 인계·승인 기록·검토 결과는 1인용과 같은 자리에 두고, 끝낼 때만 `.claude/tasks/<작업>/`으로 옮깁니다. 1인용의 훅과 스크립트가 그대로 돌고, main에서는 작업마다 폴더가 달라 충돌하지 않습니다.
- **main의 승인 상태를 작업 브랜치의 승인 기록에 옮겨 적습니다.** `task.py start`와 `sync`가 "요구사항·설계가 main에 있다"를 승인 줄로 적어, 1인용의 잠금(관문 ⓪ 전 설계 문서, 설계 확인 전 앱 코드)이 팀에서도 그대로 돕니다.
- **브랜치 이동은 세션이 아니라 사람이 합니다.** 세션이 연 채로 브랜치가 바뀌면 인계와 개인 기록이 다른 작업 것과 섞입니다. `task.py`는 세션이 끝난 상태에서만 돌고, 개인 기록을 작업별로 치워 두었다가 꺼냅니다.
- **사용자가 한 말의 원문은 개인 것으로 두고 커밋하지 않습니다.** 팀이 공유하는 것은 결정(`decisions.md`)입니다.
- **팀 규칙은 1인용 저장소에 넣지 않습니다.** 1인용의 훅과 스크립트는 `.claude/scripts/harness_ext.py`가 있을 때만 그 안의 함수를 부릅니다(연결 지점). 1인용만 쓰는 사람에게는 팀 파일이 가지 않습니다.

초안별 검토 지적과 처리, 오류 상황 표, PR 검사 항목의 근거까지 담은 전체 설계 기록은 [`team-design.md`](files/.claude/docs/team-design.md)에, 명령과 검사 항목 전체는 [`team.md`](files/.claude/docs/team.md)에 있습니다.

**이 저장소의 파일**

```
claude-code-harness-team/
├── install.py              # 얹기 · 확인(--check) · 떼어 내기(--remove)
├── claude-md-section.md    # CLAUDE.md에 들어가는 팀 방식 절
└── files/.claude/
    ├── scripts/
    │   ├── harness_ext.py  # 1인용 하네스가 부르는 연결 파일(팀 규칙은 여기서 시작)
    │   ├── team_lib.py     # 팀 판정 함수
    │   ├── task.py         # 작업 시작 · 옮기기 · 맞추기 · 끝내기
    │   ├── team-check.py   # PR 검사(C1~C12)
    │   └── team-test.py    # 팀 부가 기능의 시험
    └── docs/
        ├── team.md         # 명령과 검사 항목 전체
        └── team-design.md  # 이렇게 만든 이유(설계 기록)
```

**시험**: 팀 부가 기능을 얹은 프로젝트(또는 1인용 하네스 저장소의 복사본)에서 `.claude/scripts/team-test.py -v`를 돌립니다. 임시 복사본에서 500여 가지를 검사하며 2분쯤 걸립니다.

## 한계

- **훅은 각자 끌 수 있습니다.** 세션의 실수를 막는 장치이고, 최종 판정은 PR 검사와 브랜치 보호가 합니다.
- **누가 승인했는지는 브랜치 보호와 CODEOWNERS만 강제합니다.** 걸 수 없는 저장소에서는 "main에 있는 것이 승인된 것"이 팀의 약속으로만 남습니다(권고 방식).
- **검토 결과의 내용이 진짜인지는 검사하지 못합니다.** 관리인이 PR에서 `.claude/tasks/<작업>/reviews/`를 직접 봅니다. 쓰기 권한이 있는 팀원이 일부러 속이는 것은 막지 않습니다.
- **관문 ①·②는 작업자 본인이 승인합니다.** 실질 검증은 독립 검토와 관리인의 PR 승인이 맡습니다.
- **한 폴더에서는 한 번에 한 작업만 합니다.** 여러 작업을 동시에 열려면 저장소를 따로 clone 합니다.
- **지원하지 않는 것:** rebase, 작업 도중 브랜치 이름 바꾸기, 다른 사람의 끝나지 않은 브랜치 위에 작업 쌓기, GitHub가 아닌 곳.
- **develop 구조에서 출시 PR의 병합 방식은 강제하지 못합니다.** 검사는 "`develop`에서 올렸는가"만 봅니다. Squash로 합치지 않는 것은 사람이 지켜야 합니다.
- **아직 확인하지 않은 것:** PR 검사는 시험용 가짜 GitHub 서버로만 확인했습니다. 실제 GitHub 저장소의 PR과 브랜치 보호 아래에서는 아직 돌려 보지 않았습니다. 처음 적용할 때 첫 PR(요구사항)에서 `harness-team` 검사가 뜨고 통과하는지 확인하세요.

## 라이선스

MIT
