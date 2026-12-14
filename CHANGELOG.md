# 변경 이력

| 버전 | 날짜 | 내용 |
|---|---|---|
| v1.1 | 2026-12-14 | develop 구조를 고를 수 있게 함. `team.release`(예: `"base": "develop", "release": "main"`)를 적으면 작업은 base에 모이고 release로는 출시 PR만 간다. PR 검사가 release로 가는 PR은 "이 저장소의 base에서 올렸는가"만 보고 커밋 상태 `harness-team-release`를 남긴다(`harness-team`과 이름을 나눈 이유: 커밋 상태는 커밋에 붙어서, 같은 브랜치가 양쪽으로 PR을 열면 결과가 서로 덮어쓴다). `setup.py`가 release 브랜치 보호와 병합 방식(Create a merge commit)을 안내하고, 워크플로의 대상 브랜치에 release를 더한다. hotfix 브랜치는 두지 않는다. 승인 기록의 표시(`main@…`)와 안내 문구의 "main"이 `team.base`의 이름으로 나온다(base가 main인 팀은 그대로). `release`를 적지 않은 팀은 달라지는 것이 없다. 시험 "팀: develop 구조" 56가지 추가(모두 562가지). 사용자 결정 2건은 `team-design.md` 19절 |
| v1.0 | 2026-12-12 | claude-code-harness v9.0에 들어 있던 팀 방식을 떼어 이 저장소로 옮김(1인용 v9.1 이상 위에 얹는다). 팀 규칙은 그대로이고 자리만 바뀜: 보호 훅의 팀 규칙·승인 규칙·시작글 머리·setup의 팀 부분은 `harness_ext.py`로, 팀 판정 함수는 `team_lib.py`로, 팀 시험은 `team-test.py`로. `install.py`(얹기·`--check`·`--remove`) 추가. 달라진 것 하나: `team` 절의 값이 `{…}` 꼴이 아닐 때(`true`·글자·`[]`·`null`) v9.0에서는 1인용으로 내려갔지만, 이제는 팀 방식이 켜진 채로 쓰기·커밋·기록을 모두 막고 알림. `task.py`도 `team` 절이 틀렸으면 `list` 말고는 돌지 않음 |
