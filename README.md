# 워렌막둥 — 국내 주식 자동 갱신 모바일 웹 앱

GitHub Pages + GitHub Actions를 이용해 별도 서버나 유료 API 키 없이 **국내 주식 시세·차트·뉴스를 자동으로 갱신**하는 모바일 웹 앱입니다.

## 3단계 배포 방법

1. **GitHub 저장소 만들기**
   - GitHub에서 새 Public(또는 Private) 저장소를 만들고 이 폴더의 모든 파일(`index.html`, `watchlist.json`, `quotes.json`, `scripts/`, `.github/`)을 업로드합니다.
   - 업로드 시 숨김 폴더(`.github/workflows/update_quotes.yml`)도 함께 올라갔는지 확인하세요.

2. **GitHub Pages 켜기**
   - 저장소 `Settings` → `Pages` → `Build and deployment`에서 `Source`를 **Deploy from a branch**, `Branch`를 **main / (root)**로 저장합니다.
   - `Actions` 탭에서 **Update Korean Stock Quotes** 워크플로우가 활성화되어 있는지 확인하고, 필요하면 `Run workflow`를 한 번 눌러 바로 테스트하세요.

3. **핸드폰 홈 화면에 앱으로 추가하기**
   - 발급된 `https://<아이디>.github.io/<저장소명>/` 주소를 스마트폰 **Safari(아이폰)** 또는 **Chrome(안드로이드)**으로 엽니다.
   - 공유/메뉴 버튼 → **홈 화면에 추가**를 누르면 앱 아이콘으로 실행됩니다.

## 종목 추가·수정하기
- `watchlist.json` 파일에 종목 코드(`ticker`), 종목명(`name`), 시장(`exchange`), 업종(`sector`)을 추가하고 저장하면 다음 자동 실행(장중 30분 간격)부터 `quotes.json`에 함께 반영됩니다.
