# 2026-10-25 관측: 요청 프로세스 인증 거절

HeavyMach 실기기 검사 중 발생한 macOS CUA 사례다. 다음 실행의 상태를 미리 단정하지 않는다.

## 최종 결과: 서버 갱신 후 복구 성공

공식 앱 CLI로 `app-server daemon update --from-cli --yes`를 실행했다. 명령은 종료 요청60초 후 자체 종료 절차를 수행하고 새 서버PID33435를 시작했다. 설치/실행/앱CLI 버전 모두 `0.164.0-alpha.11.1`로 일치했다. 실행 중 대화가 중단됐지만 서버 복구 메시지로 같은 대화가 이어졌다. 수동 kill이나 인증 우회는 사용하지 않았다.

그 뒤 현재 CUA의 `getState()`가0.434초에 정상 앱 목록을 반환했고 `getApp("com.apple.dt.Xcode")`가 실제 HeavyMachValidation/PaleMirror 창을 읽었다. Device Hub의 PaleMirror 화면 연결과 가로 표시, 실제 아이폰 터치로 타이틀→슬롯→미션→게임 진입이 성공했다. 오른쪽 이동과 사격, 홈 이동 후 앱 복귀의 정지 메뉴도 실제 화면에서 확인했다. 따라서 이 환경의 연결 복구는 검증됐다. 버전 갱신과 서버/도구 프로세스 재생성이 함께 일어났으므로 내부의 단일 인증 조건까지 분리 증명한 것은 아니다.

이전의 '직접 갱신 API가 없다'는 판단은 불완전했다. 공식 CLI의 daemon 관리 명령이 있었다. 향후 동일 증상은 이 명령의 현재 help와 버전부터 확인한다. `--from-cli`는 현재 앱 버전을 고정한다. 다음 앱 업데이트 후에도 서버 버전을 비교하고 필요할 때 승인 범위에서 갱신한다. 자동 주기 재시작이나 영구 무장애를 구현/보장한 것은 아니다.

증거: `/tmp/cua-recovery-20261025/daemon-update.log`, `daemon-version-before.json`, `after-daemon-update.json`, 대화의 CUA 반환 화면. 이하 기록은 복구 전 시도다.

- `cua.getState()`와 `cua.getApp("Xcode")`: `Sky Computer Use native pipe startup failed`.
- 서비스 PID18966, 정상 소켓 존재, 코드 서명 검증 통과. `js_reset`만으로 해결되지 않음.
- 정확한 서비스 PID와 경로를 확인하고 SIGTERM 후 CUA 정상 진입으로 재시작. 새 PID31722. 재연결은 동일하게 실패.
- 새 서비스 로그: `Sender process is not authenticated` 반복. 호스트 앱의 같은 시간대 로그: `browser-use native pipe rejected socket peer reason=untrusted-process-ancestry`.
- 소켓·프로세스가 존재해도 요청자 인증에 실패할 수 있다. 브라우저 로그와 native 서비스 로그의 동일 원인은 미확정이며 별개 관측으로 보존한다.
- 설치본과 공식 앱 포함 서비스는 버전26.1021.1001631, 실행파일 SHA-256 `47ad8bdd901e4e55de649c319e8590eda3308f5f69c11d75486e13bd90bedeb7`로 일치했다.
- 키체인·TCC·신뢰 목록·바이너리·캐시 설정은 변경하지 않았다. 호스트의 인증된 연결 갱신 이후 CUA 재검증이 남았다. 호스트 재시작의 성공을 확인한 기록이 아니다.

Xcode CLI의 `errSecInternalComponent`는 별개 사건이다. 보안 로그에서 `CSSMERR_CSP_NO_USER_INTERACTION`을 확인했다. 사용자 GUI 빌드 앱의 정상 서명과 devicectl 설치·실행 성공을 CUA 인증 복구로 혼동하지 않는다.

## 공식 설정 경로

[OpenAI Computer/Browser 사용 안내](https://developers.openai.com/training/walkthroughs/using-your-computer-and-browser)는 데스크톱 앱의 Work → Plugins 설치, Work locally, Settings → Computer use의 앱 접근 설정을 안내한다. macOS 화면 녹화와 손쉬운 사용 권한이 필요하다. 이 문서는 위 인증 거절의 확정 해결법을 제시하지 않는다.

당시 로컬 진단은 `/tmp/cua-recovery-20261025/`에 저장했다. 임시 파일이 없다면 새 진단을 수집한다. 진단 스크립트는 정상 UI 접근을 대신하지 않는다.

## 15:52 사용자 호스트 재시작 후 확인

사용자가 ChatGPT 앱을 완전히 종료하고 다시 열었다. 실제 새 호스트PID32050(15:51:58 시작)과 그 자식 서비스PID32556을 확인했다. `js_reset` 뒤 `cua.getState()`는 같은 native pipe 오류였다. 직후1분 로그에 요청자 인증 거절49건, 새 호스트 로그에도06:52:29 UTC `untrusted-process-ancestry`가 남았다. 따라서 이 환경에서 호스트 재시작만으로 해결되지 않았음이 확인됐다. 같은 재시작을 다시 요구하지 않는다. 지원되는 플러그인/호스트 연결 갱신이 가능한지 확인하되, 현재 제공 도구에는 해당 인증 연결을 직접 갱신하는 API가 없었다. 신뢰 검증을 완화하지 않았다.

근거: `/tmp/cua-recovery-20261025/after-host-restart.json`, 프로젝트 보존본 `HeavyMach/build/cua-recovery-20261025/after-host-restart.json`. 같은 시각 폰의 치트 앱PID58834는 계속 실행 중이었다. 실제 조작 검증은 미완료다.

## 후속 발견: 앱과 별도로 유지되는 서버

도구 서버의 부모PID210은10월19일부터 실행된 영속 app-server daemon이었다. 현재 앱CLI `codex app-server daemon version` 결과: `cliVersion=0.164.0-alpha.11.1`, `managedCodexVersion=appServerVersion=0.162.0-alpha.17.2`. 사용자 앱 재시작은 이 서버를 갱신하지 않았다. 이 버전 차이가 인증 거절의 원인인지는 업데이트 후 실제 CUA 재검증으로 판정해야 한다.

현재 공식 CLI는 `codex app-server daemon update --from-cli --yes`를 지원한다. `--from-cli`는 실행 중인 CLI 패키지를 복사해 고정한다. `update --help`는 실행 중 작업이 중단될 수 있음을 알린다. 사용자가 연결 복구를 명시 요청했으므로 현재 앱에 포함된 서명 CLI로 갱신을 진행한다. 이 항목을 읽는 다음 실행은 버전·프로세스·갱신 로그부터 확인하고 이미 갱신됐다면 반복하지 않는다. 갱신 기록은 `/tmp/cua-recovery-20261025/daemon-update.log`, 사전 버전은 `daemon-version-before.json`에 저장한다. 아직 이 문단 작성 시점에는 갱신·복구 성공을 확인하지 않았다.
