# Báo cáo cá nhân · Day26 Release gate — TranVietAnh-2A202604029

> Mọi nhận định dẫn bằng chứng của chính lần chạy: version/digest, metric trong report, dòng audit, ticket id. Không có key hay dữ liệu cá nhân thật trong báo cáo.
>
> **Ghi chú trạng thái:** các lần chạy hiện tại được thực hiện **offline (`--no-trace`)** vì lúc làm chưa có key Langfuse, nên `trace_id` trong report đang là `null`. Các chỗ `<TRACE_ID>` bên dưới sẽ được điền sau khi chạy lại có trace. Mock LLM là deterministic nên metric giữ nguyên khi chạy lại, chỉ `release_id` và `trace_id` thay đổi.

## 1. Thông tin

- Họ tên: Trần Việt Anh
- MSSV (trùng `student.yaml`): 2A202604029
- Email: <điền email>
- Link repository: https://github.com/Vietzanh/K5-Track2-DAY26-TranVietAnh-2A202604029-LLMOps-AgentOps-Release-Observability
- Dataset version (in ra khi chạy `eval`): `ds-efa9cb5ca6` (main, 20 ticket); `ds-ff5f3bbdfe` (peak, bonus B2)
- Hệ điều hành / Python: Windows 11 / Python 3.11.9

## 2. CP1 — Trace agent ADK

- Code TODO 2–7 đã hoàn thành trong `src/part1_adk_tracing.py`:
  - TODO 2: `GoogleADKInstrumentor().instrument()`
  - TODO 3: `hello_agent` có instruction bắt buộc gọi `say_hello`, `tools=[say_hello]`
  - TODO 4: `trace_name="hello-agent-request"`, `tags=["google-adk","cookbook"]`, `metadata={"example":"named-trace"}`
  - TODO 5: `researcher.output_key="research_facts"`, writer đọc `{research_facts}`, `edges=[("START", researcher, writer)]`
  - TODO 6: `predefined_trace_id = Langfuse.create_trace_id()`
  - TODO 7: `langfuse.create_score(trace_id=predefined_trace_id, name="user-feedback", value=1, data_type="NUMERIC", comment="The answer was helpful.")`
- Trace Example 1 (span tool): `<TRACE_ID>`, ảnh `submission/evidence/cp1-trace-example1.png`
- Trace Example 2 `hello-agent-request` (tag + metadata): `<TRACE_ID>`, ảnh `cp1-trace-named.png`
- Trace Example 3 `research-pipeline` (span riêng từng agent + token): `<TRACE_ID>`, ảnh `cp1-trace-pipeline.png`
- Trace Example 4 `adk-request` (score `user-feedback`=1): `<Scored trace_id in ra>`, ảnh `cp1-trace-score.png`
- **Vì sao Example 2 phải dùng `run_async()`:** `propagate_attributes(...)` đặt tên, tag và metadata vào OTel context (Python `contextvars`) của task hiện tại. Đọc mã nguồn `google.adk.runners.Runner.run` (ADK 2.16.1) thấy `run()` đồng bộ thực chất tạo **một thread nền với event loop riêng** (`_asyncio_thread_main`) rồi gọi `run_async` trong thread đó. Thread mới không thừa hưởng context của khối `with propagate_attributes(...)`, nên span của agent/LLM/tool sinh ra sẽ thiếu tên, tag và metadata. `run_async()` chạy ngay trong cùng task, nên context được giữ và mọi span con mang đủ thuộc tính.

## 3. CP2 — Release unit và baseline

- Digest của v1: `sha256:417e8368e80dc27a`
- **Trường nào nằm trong digest, trường nào không, vì sao:** digest chỉ băm `model`, `params`, `prompt`, `tools` (PINNED_FIELDS), vì đây là các trường quyết định hành vi của trợ lý. `name`, `description`, `commit_message` là mô tả: sửa chúng không làm output khác, nên không được làm đổi digest (test `test_digest_ignores_description`). Trước khi băm, dữ liệu được chuẩn hóa thành canonical JSON (`sort_keys=True`, separators cố định), nên thứ tự key, kể cả key lồng trong `params`, không ảnh hưởng tới digest.
- **Metric baseline v1** (`submission/reports/eval-v1-417e8368.json`): score **68.3%** [category 80.0%, priority **60.0%**, escalate 65.0%], json_valid 95.0%, tool_error 0.0%, p95 1082.3 ms, cost/item $0.000064.
- **Field yếu nhất: `priority` (60%).** Ví dụ minh họa:
  - Ticket **T002** ("Đơn LX887507 ghi sai số nhà... đang bị giữ ở bưu cục Vinh"): gold `P2`, v1 trả `"priority": "P3"`. Trace: `<TRACE_ID>`
  - Ticket **T005** ("chờ đơn LX776116 đã quá hạn 5 ngày..."): gold `P2`, v1 trả `"priority": "P3"`. Trace: `<TRACE_ID>`
  - (Thêm: T027 câu hỏi đổi số điện thoại, gold `P3`, v1 trả `P1`; T039 khách VIP trễ 6 ngày, gold `P1`, v1 trả `P2`.) Nguyên nhân: prompt v1 chỉ ghi "priority là P1, P2 hoặc P3" mà không có luật phân biệt.
- **Sửa `v1.yaml` sau khi đăng ký** (đổi temperature 0.2 → 0.3, chạy `eval --label production`, log `submission/evidence/cp2-tamper-v1.txt`): CLI dừng với thông báo *"digest sha256:f749318531a3be89 khác sha256:417e8368e80dc27a trong registry. Version là bất biến"*. Sau đó đã hoàn tác bằng `git checkout`. Như vậy là đúng: nếu "v1" có thể bị sửa âm thầm thì rollback về v1 không còn khôi phục đúng thứ đã chạy, và trace gắn `v1-417e8368` sẽ chỉ sai bundle. Muốn thay đổi thì phải tạo version mới.

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE** (`submission/evidence/cp3-gate-inconclusive.txt`):
  `eval --bundle release/bundles/v1.yaml --limit 10` → `gate --baseline eval-v1-417e8368.json --candidate eval-v1-limit10.json` → **INCONCLUSIVE**, exit code 2, lý do `candidate: n=10 < min_samples=15`. Đáng chú ý: candidate thực chất chính là v1, nhưng 10 mẫu không đủ để kết luận.
- **Lần thử với bundle `scratch/v1-temp.yaml`** (v1 với temperature 0.2 → 0.8; `submission/evidence/cp3-gate-scratch.txt`): **FAIL**, exit code 1.

  | Check | Giá trị | Ngưỡng | Kết quả |
  |---|---|---|---|
  | json_valid_rate | 0.95 | ≥ 0.95 | OK |
  | tool_error_rate | 0.00 | ≤ 0.05 | OK |
  | score_drop | **0.05** (68.3% → 63.3%) | ≤ 0.02 | **X** |
  | p95_latency_ratio | 1.00 | ≤ 1.3 | OK |
  | cost_ratio | 1.00 | ≤ 2.0 | OK |

  Giải thích: mock LLM phạt độ chính xác khi temperature > 0.3 (`(0.8−0.3)·0.2 = 0.1`), làm category 80→75% và escalate 65→55%. Latency và cost không đổi vì prompt giữ nguyên. JSON chưa hỏng vì temperature chưa vượt 1.0.
- **INCONCLUSIVE khác FAIL thế nào, vì sao không được coi là PASS:** FAIL nghĩa là *đủ bằng chứng* và bằng chứng cho thấy bản này tệ hơn. INCONCLUSIVE nghĩa là *chưa đủ bằng chứng* để nói gì cả (ít mẫu, judge chưa chấm đủ, thiếu metric). Coi INCONCLUSIVE là PASS tức là cho một bản chưa được kiểm chứng lên production. Ví dụ ở CP4, lần chạy `--judge-timeout 0.3` chỉ chấm được 15/20 ticket, tức 25% hành vi chưa được ai nhìn tới. Còn coi INCONCLUSIVE là FAIL thì sẽ khiến người ta sửa bundle vô ích, trong khi việc cần làm là thu thêm bằng chứng. Vì vậy action tương ứng là `paused`, không phải `blocked`.
- **Vì sao `score_drop` so với baseline:** lần thử scratch ở trên là minh chứng. Candidate đạt 63.3%. Nếu policy chỉ có ngưỡng tuyệt đối kiểu "score ≥ 60%" thì bản này PASS, dù khách hàng thực tế nhận chất lượng tụt 5 điểm so với production. Ngưỡng tuyệt đối chỉ trả lời "có tệ tới mức không chấp nhận được không", còn so với baseline trả lời "có tệ hơn cái đang chạy không". Release gate cần trả lời câu thứ hai.

## 5. CP4 — Candidate và phát hành

- **Sửa gì trong `v2.yaml`, nhắm vào điểm yếu nào ở CP2:** chỉ sửa `prompt`, giữ nguyên model `logix-mini`, temperature 0.2, max_tokens 256, tools:
  1. **Luật priority** rõ ràng cho từng mức `P1: ...`, `P2: ...`, `P3: ...` → nhắm vào priority 60% (điểm yếu nhất).
  2. **Luật escalate** ("escalate = true khi ticket là P1 hoặc khách đòi bồi thường...") → nhắm vào escalate 65% (điểm yếu thứ hai).
  3. **Một ví dụ mẫu** input → JSON đầu ra.
- **Metric v1 → v2** (`submission/reports/rel-5fb122a192-baseline.json` / `-candidate.json`):

| Metric | v1 | v2 |
|---|---|---|
| score | 68.3% | **86.7%** (+18.3 điểm) |
| category / priority / escalate | 80.0% / 60.0% / 65.0% | 90.0% / **85.0%** / **85.0%** |
| json_valid / tool_error | 95.0% / 0.0% | 95.0% / 0.0% |
| p95 latency | 1082.3 ms | 1146.1 ms |
| cost / item | $0.000064 | $0.000086 |

  Priority tăng nhiều nhất (+25 điểm): T002, T005 từ P3 sai thành P2 đúng; T027 từ P1 thành P3 đúng; T039 từ P2 thành P1 đúng.
- **Đánh đổi cost/latency:** prompt dài hơn → nhiều input token hơn. Cost tăng **×1.344** (giới hạn ×2.0, còn dư khoảng 33%). p95 tăng **×1.059** (+64 ms, giới hạn ×1.3). Không đổi sang `logix-pro`, vì model đó đắt khoảng 16 lần token và vượt `cost_ratio_max`.
- **Release:**
  - `paused`: release `rel-21b32bb12f`, lệnh `release --judge-timeout 0.3` → INCONCLUSIVE (`judge_coverage=0.750 < 0.9` cho cả baseline và candidate), production giữ v1. Dù candidate trên 15 ticket đã chấm có score 88.9%, gate vẫn không cho qua. Evidence: `submission/evidence/cp4-release-paused.txt`, `submission/reports/rel-21b32bb12f-*.json`.
  - `promoted`: release `rel-5fb122a192`, gate PASS, production v1 → **v2** (`sha256:096363e9f2af2d6e`). Evidence: `cp4-release-promoted.txt`, `submission/reports/rel-5fb122a192-*.json`.
- Link PR có check `eval-gate` xanh: `<link PR v2>`, ảnh `submission/evidence/cp4-pr-green.png`
- So sánh trace v1 và v2 trên cùng ticket T002: v1 `<TRACE_ID>` (`"priority": "P3"`) và v2 `<TRACE_ID>` (`"priority": "P2"`), ảnh `cp4-trace-v1-vs-v2.png`

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline** (GMT+7, ngày 12/12/2026, lấy từ `release/audit_log.jsonl`):

| Giờ | Sự kiện | Release id | Production sau |
|---|---|---|---|
| 20:51:01 | v2 được promote (gate PASS) | rel-5fb122a192 | v2 |
| ~20:51 | Đồng nghiệp đẩy `v3-hotfix.yaml` ("Tăng độ sáng tạo cho phần summary gửi khách") | — | v2 |
| 20:51:10 | Gate **FAIL** → **blocked** | rel-2d77a592b9 | v2 |
| 20:51:26 | Sales ép → **override-promoted** qua `emergency-promotion-v1`, ticket INC-2604 | rel-2aeb036ae0 | v3 |
| ~20:51:27 | `eval --label production` → thấy regression: score 58.3%, json_valid 85% | — | v3 |
| 20:51:28 | **rolled-back** về v2 | rel-50ac08a102 | v2 |

- **Thay đổi trong hotfix** (`submission/evidence/cp5-diff.txt`): trường pinned khác nhau duy nhất là `params`:
  `{"temperature": 0.2, "max_tokens": 256}` → `{"temperature": 1.3, "max_tokens": 256}`. Digest v3 `sha256:b60a38f9a7465fff`.
- **Nguyên nhân gốc và chuỗi bằng chứng:**
  1. **Trường bị đổi:** `params.temperature` 0.2 → 1.3, tức gấp 6.5 lần, quá cao cho tác vụ phân loại có output JSON cố định. Commit message chỉ nói tới "summary" nhưng temperature áp dụng cho **toàn bộ** output, kể cả `category`, `priority`, `escalate` và cú pháp JSON.
  2. **Biểu hiện trong trace** (lọc version `cand-b60a38f9`):
     - **T002**: v2 trả JSON đúng hoàn toàn, v3 trả `{"category": "sai_dia_chi", "priority": P3", ...}`, **JSON hỏng** (mất dấu `"`), cả 3 field bị chấm sai. Trace `<TRACE_ID>`
     - **T024**: v3 trả `"priority": P2"`, **JSON hỏng**. Trace `<TRACE_ID>`
     - **T014**: JSON hợp lệ nhưng sai cả 3 field (category `khac` thay vì `hoan_tien` mà v2 trả đúng, priority `P3`, escalate `true`). Trace `<TRACE_ID>`
     - Tổng cộng 10/20 ticket đổi kết quả theo hướng xấu đi so với v2 (T002, T004, T005, T007, T014, T023, T024, T039, T040, T046).
  3. **Check gate hỏng** (`submission/reports/rel-2d77a592b9-gate.json`):
     - `json_valid_rate` = **0.85** < 0.95 (2 trên 20 output hỏng JSON: T002, T024)
     - `score_drop` = **0.2833** > 0.02 (86.7% → 58.3%; category 90→55%, priority 85→60%, escalate 85→60%)
     - tool_error, p95 (×0.995), cost (×0.988) đều đạt: lỗi này **không** làm chậm hay đắt hơn, nên chỉ giám sát latency/cost sẽ không thấy.
- **Nếu policy chỉ có ngưỡng tuyệt đối, lỗi này có bị bắt không?** **Có, nhưng chỉ nhờ `json_valid_rate`**: 0.85 < 0.95 → FAIL. Tuy nhiên đó là may mắn: chỉ cần 1 trên 20 output hỏng JSON (0.95) là bản này sẽ lọt, dù score tụt **28.3 điểm**. Thí nghiệm CP3 (temperature 0.8) chứng minh điều này: json_valid vẫn 0.95, mọi ngưỡng tuyệt đối đều đạt, chỉ `score_drop` = 0.05 bắt được. Nói cách khác, ngưỡng tuyệt đối chỉ bắt lỗi nặng tới mức phá định dạng, còn ngưỡng tương đối bắt được suy giảm chất lượng.
- **Override:** name `emergency-promotion-v1`, reason "Sales yeu cau len hotfix summary ngay trong toi, chap nhan rui ro va theo doi sat", ticket `INC-2604` (`rel-2aeb036ae0`). Override nên được kiểm soát thế nào:
  - Chỉ cho phép các đường override **có tên** trong policy, bắt buộc reason và ticket (code đã raise `ValueError` nếu thiếu, kể cả reason chỉ có khoảng trắng).
  - Yêu cầu **người phê duyệt thứ hai** (two-person rule), không để chính người đẩy hotfix tự override.
  - Override phải đi kèm **thời hạn và kế hoạch rollback**: tự động chạy `eval --label production` sau override và cảnh báo hoặc rollback nếu score tụt quá ngưỡng.
  - Theo dõi tần suất override: override thường xuyên là dấu hiệu policy hoặc quy trình có vấn đề.
- **Rollback:** `python src/run.py rollback --to-version 2 --reason "v3-hotfix (temperature 1.3) lam hong JSON 15% va tut score 28 diem" --ticket INC-2604` → `rel-50ac08a102`, production v3 → v2. Thời gian thực thi lệnh đo được **0.83 giây** (`submission/evidence/cp5-rollback.txt`). Chỉ cần: số version đích, lý do, mã ticket. Nhanh hơn rollback code vì rollback ở đây **chỉ dời nhãn** `production` trong registry, không build, không deploy, không chạy eval lại. Điều này khả thi vì v2 là **version bất biến** có digest, còn nguyên trong registry, đảm bảo khôi phục đúng 100% thứ đã chạy trước đó.
- **Phòng ngừa:**
  - Thêm check tuyệt đối riêng cho `params.temperature` (ví dụ ≤ 0.5 cho tác vụ phân loại) hoặc lint bundle trong CI.
  - Thêm ngưỡng tương đối cho **từng field** (không chỉ score trung bình) và cho `json_valid_rate` so với baseline.
  - Bật branch protection: check `eval-gate` là required, không ai merge được khi đỏ.
  - Sau override, tự động chạy eval production và tự rollback nếu regression vượt ngưỡng.
  - Không phát hành lúc 23h khi không có người trực; hotfix vẫn phải qua review.
- Link PR có check `eval-gate` đỏ: `<link PR v3-hotfix>`, ảnh `submission/evidence/cp5-pr-red.png`

## 7. Bonus

- **B1 — Canary** (`src/lab/canary.py`, `tests/test_my_canary.py`, 4 test pass):
  - `test_ramp_up_never_moves_open_sessions`: 400 session gán ở 5%, tăng 25% → 50%, mọi session cũ giữ nguyên cohort. Đã kiểm chứng test này **fail** khi thay `assign` bằng bản "bốc thăm lại theo tỉ lệ hiện tại".
  - `test_new_sessions_follow_current_percent_and_old_ones_stay`: tỉ lệ mới chỉ áp dụng cho session mới.
  - `test_abort_drains_canary_and_routes_new_sessions_to_stable`: abort trả đúng danh sách canary đã sắp xếp, session cũ giữ cohort để drain, session mới (kể cả khi lỡ `set_percent` lại) đi stable.
  - `test_end_session_releases_assignment`: đóng ticket thì giải phóng assignment.
  - **Vì sao hash ổn định theo session_id vẫn chưa đủ:** hash cho bucket cố định, nhưng **ngưỡng thay đổi**. Session có bucket 10: lúc 5% là stable (10 ≥ 5), lúc tăng 25% thành canary (10 < 25). Nếu mỗi lượt lại so bucket với tỉ lệ hiện tại, ticket đang mở bị đổi bundle giữa hội thoại. Phải **lưu cohort ở lần gán đầu** (`assignments`) và tỉ lệ chỉ áp dụng cho session mới.
- **B2 — Drift** (`submission/evidence/b2-drift.txt`, `b2-eval-peak.txt`):

  | category | bộ của tôi | cao điểm |
  |---|---|---|
  | giao_tre | 35.0% | 57.5% |
  | hang_hong | 20.0% | 5.0% |
  | sai_dia_chi | 25.0% | 17.5% |
  | hoan_tien | 10.0% | 10.0% |
  | khac | 10.0% | 10.0% |

  **PSI = 0.3464 → `drift`** (> 0.2). Đóng góp lớn nhất: hang_hong (≈0.208) và giao_tre (≈0.112).
  Metric production (v2, bundle **không đổi**) trên dữ liệu peak (`ds-ff5f3bbdfe`): score 86.7% → 85.0%, category 90 → 80%, priority 85 → 90%, **json_valid 95% → 90%**, tức đã **dưới ngưỡng tuyệt đối 0.95** dù không ai đổi bundle. Vậy drift có làm metric production thay đổi.
  **Ngưỡng cảnh báo đề xuất:** tính PSI trên cửa sổ trượt đủ lớn (≥ 200 ticket; với 20 ticket chỉ cần đổi vài ticket là PSI nhảy mạnh), `watch` khi PSI > 0.1, **alert** khi PSI > 0.2 **liên tục 2 cửa sổ** **và** kèm metric chất lượng trên mẫu có nhãn (json_valid hoặc score) tụt. Chỉ PSI cao mà metric ổn thì ghi nhận, không gọi người trực, để tránh báo động giả theo mùa đã biết trước.

## 8. Khó khăn và cách xử lý

- Chưa có key Langfuse và Gemini lúc làm → chạy CP2–CP5 bằng `--no-trace` (RULES cho phép chạy offline); CP1 đã viết code nhưng chưa chạy được. Cần chạy lại có trace để lấy trace id và ảnh chụp.
- Google ADK 2.x dùng `Workflow(edges=...)` thay cho `SequentialAgent`: đọc signature `Workflow` và thử dựng graph để xác nhận cú pháp chuỗi cạnh `("START", researcher, writer)`.
- Thứ tự `ci` trên PR phụ thuộc `registry.json` trên nhánh: PR thêm v2 phải được tạo khi registry còn production = v1 thì so sánh mới có ý nghĩa.

## 9. Tự đánh giá

- Điểm tự chấm theo `RUBRIC.md`: C2–C5 phần code và report đã đủ (test công khai 13/13 pass, đã thử thêm các trường hợp biên: thiếu metric, giá trị None, n đúng bằng 15, coverage đúng bằng 0.9, score_drop đúng bằng 0.02, nhiều check hỏng cùng lúc, override sai tên hoặc thiếu ticket). Phần còn thiếu: trace/ảnh Langfuse (C1, một phần C2/C4/C5) và ảnh PR (C4, C5).
- Điều học được nhiều nhất: một thay đổi "nhỏ" một con số (temperature) có thể làm score tụt 28 điểm mà không đổi latency hay cost. Chỉ một gate **so với baseline** cộng với **trace theo version** mới bắt và giải thích được loại lỗi này.

## 10. Tài liệu tham khảo

- Tài liệu đã dùng: README/CHECKPOINTS/RUBRIC của lab; Langfuse cookbook "Observability for Google ADK"; mã nguồn `google-adk` 2.16.1 (`Runner.run`, `Workflow`).
- Công cụ AI đã dùng: Claude Code, dùng để giải thích khái niệm, gợi ý và viết code TODO (bundle, gate, release, canary, drift, CP1), chạy các lệnh CLI và soạn nháp báo cáo từ số liệu của chính lần chạy.
