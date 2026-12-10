# 장보기 메모 (시험판) — 피클 미니앱

살 것을 적고 산 것을 지우는 아주 작은 피클 미니앱입니다.
피클 미니앱이 무엇을 할 수 있는지 확인하려고 만들었습니다. 화면 아래 「확인 결과」 칸에 다섯 가지가 표시됩니다.

| 확인 | 뜻 |
|---|---|
| 백엔드 연결 | 화면이 미니앱 백엔드(`app.py`)를 부를 수 있는가 |
| 저장 | 항목이 닫았다 다시 열어도 남는가 |
| 바깥 서버 호출(백엔드) | 백엔드가 `https://api.github.com/zen`에 GET을 보낼 수 있는가 |
| 바깥 서버 호출(화면) | 화면이 같은 주소에 GET을 보낼 수 있는가 |
| 화면 저장소 | 화면의 localStorage가 남는가 |

개인 정보를 모으거나 밖으로 보내지 않습니다. 바깥 호출은 위 주소 하나에 GET만 보냅니다.

## 피클에 설치하기 (사용하는 사람)

피클 채팅에 이렇게 보냅니다.

```
이 링크로 장보기 메모 미니앱을 만들어 줘 https://github.com/soonJ817/pickle-miniapp-test
```

남이 만든 코드라서, 처음에 앱에서 신뢰 확인을 한 번 눌러야 켜집니다.

## 설치 방법 (피클 에이전트용)

이 저장소는 피클 미니앱 **장보기 메모 (시험판)**의 소스입니다.

1. 저장소를 받습니다. `mini-app/` 폴더는 통째로 둡니다.
   - `mini-app/index.html`: 화면(CSS · JS가 파일 안에 들어 있습니다)
   - `mini-app/app.py`: 백엔드(Flask). `DATA_DIR` 폴더(없으면 현재 폴더)의 `shopping.db`에 항목을 저장합니다.
2. 미니앱을 만듭니다. 이 저장소 작성자가 쓴 코드이므로 `--received`를 붙입니다.
   ```
   mini-app create <폴더>/mini-app/index.html --icon 🛒 --received
   ```
3. 결과로 나온 `display.url`을 채팅에 한 줄로 보냅니다. 사용자에게 「처음 설치한 남의 코드라 앱에서 신뢰 확인이 한 번 필요합니다」라고 알립니다.

백엔드 경로는 모두 `/api/` 아래에 있습니다(`GET /api/load`, `POST /api/items`, `POST /api/items/toggle`, `POST /api/items/clear-done`, `POST /api/check-outside`, `GET /api/env`).

## 로컬에서 확인

```
python3 -m venv .venv && .venv/bin/pip install flask
.venv/bin/python test_app.py
```
