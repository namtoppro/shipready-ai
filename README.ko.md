# ShipReady AI

**같은 주문의 결제 완료 알림이 두 번 왔을 때 고객이 크레딧을 딱 한 번 받았을까?**

[English](README.md) · [스킬](skills/shipready/SKILL.md) · [관측값 작성법](skills/shipready/references/evidence.md) · [보고서 예시](examples/duplicate.md)

웹서비스의 출시 근거를 검토하는 Codex 스킬과 오프라인 파이썬 도구야. 테스트에서 관측한 값을 평가하고 중복 지급과 지급 누락을 모두 찾아내. 확인하지 못한 항목도 따로 표시해.

## 설치 없이 먼저 해보기

macOS 또는 Linux에서 Python 3.9 이상으로 저장소 루트에서 실행해. 외부 패키지, API 키, 결제 계정은 필요 없어.

```sh
python3 -IB examples/compare.py
```

| 같은 주문에 알림 2회 | 지급 횟수 | 예상 판단 |
|---|---:|---|
| 중복 지급 | 2회 | HOLD · 보류 |
| 지급 누락 | 0회 | HOLD · 보류 |
| 정상 처리 | 1회 | PASS · 데모 범위 통과 |

각 시나리오는 메모리 안에서 독립적으로 실행돼. 세 판단이 표와 일치하면 비교가 성공해. 아래 명령은 중복 지급 보고서를 출력하고 의도적으로 종료 코드 1을 반환해.

```sh
python3 -IB examples/store.py duplicate | python3 -IB skills/shipready/scripts/shipready.py check
```

## Codex에서 사용하기

[스킬 폴더](skills/shipready)를 검토한 뒤 폴더째 프로젝트의 `.agents/skills/` 또는 개인 `~/.agents/skills/` 아래에 복사해. 기존 설치가 있다면 먼저 차이를 확인해. 새 세션에서 이렇게 요청할 수 있어.

> $shipready 이번 버전 결제와 크레딧 처리를 검토해 줘. 실제로 실행한 테스트, 아직 확인하지 못한 항목과 가장 먼저 추가할 테스트를 알려줘. 코드 변경은 하지 마.

계정 분리, AI 호출 한도, 잔액 부족, 생성 실패 복구, 결제 금액 대조, 중복 지급, 환불 재처리, 부분 환불을 확인해. 에이전트는 코드와 테스트의 근거를 검토하고 도구는 입력받은 수치를 판정해.

## 내 테스트 결과로 확인하기

```sh
tool=skills/shipready/scripts/shipready.py
python3 -IB "$tool" inventory .
python3 -IB "$tool" check --subject sample-shop --revision abc1234 --json < examples/partial.json
```

첫 명령은 파일과 폴더 이름만 보고 검토할 영역을 추려. 누락된 단서만으로 해당 기능이 없다고 판단하지 않아. 두 번째 명령은 일부 관측값만 있는 예제라 종료 코드 2가 나와. 직접 쓸 때는 [입력 규격](skills/shipready/references/evidence.md)에 따라 격리된 테스트에서 측정한 값만 제공하고 저장소와 버전을 별도로 대조해. 원본 로그와 개인 정보, 키는 넣지 마.

- 0 PASS — 적용되는 모든 관측값이 조건에 맞음
- 1 HOLD — 확인된 실패가 한 건 이상 있음
- 2 INCOMPLETE — 필수 근거가 부족하거나 모든 기능이 제외됨
- 3 입력 오류 — 판정 불가

CI에서는 정상 종료와 함께 결과 본문, local 구분, 대상과 버전을 확인해. 잘못된 명령 인자도 보고서 없이 2로 종료할 수 있어. 데모는 순차 재전송 사례를 다뤄. 실제 DB 동시성, 증거의 진위, 실결제 및 운영 환경은 따로 확인해야 해. 자동 배포는 하지 않아.

## 기여

`python3 -B -m unittest discover -s tests -v`로 검사해. 규칙을 제안할 때는 정상·실패·미확인 예시와 사용자에게 미치는 영향을 함께 알려줘. 문제를 공유할 때는 합성 데이터만 사용해.

[MIT 라이선스](LICENSE)를 적용해.
