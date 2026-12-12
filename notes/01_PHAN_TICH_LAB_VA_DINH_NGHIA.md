# Phân tích lab Day26 và giải thích các định nghĩa

> File ghi chú học tập cá nhân, không phải bài nộp. Đọc file này trước, sau đó đọc [02_TONG_KET_DA_LAM.md](02_TONG_KET_DA_LAM.md) để xem từng bước đã làm và số liệu thu được.

---

## 1. Lab này để làm gì? (nói ngắn gọn)

**Câu chuyện:** Công ty LogiX-VN có một chatbot AI đọc ticket khiếu nại của khách và trả lời 3 câu hỏi:

| Trường | Ý nghĩa | Giá trị |
|---|---|---|
| `category` | Loại sự cố | `giao_tre`, `hang_hong`, `sai_dia_chi`, `hoan_tien`, `khac` |
| `priority` | Mức khẩn cấp | `P1` (gấp nhất), `P2`, `P3` |
| `escalate` | Có cần chuyển lên cấp trên không | `true` / `false` |

Một đồng nghiệp sửa cấu hình AI (đổi temperature và tool schema) lúc 23h. Chất lượng tụt suốt 2 ngày mà **không ai biết production đang chạy bản nào và cũng không biết quay lại bản cũ nào**.

**Mục đích của lab:** xây một **quy trình phát hành (release) an toàn cho ứng dụng AI**, để:

1. Luôn biết chính xác "bản nào đang chạy" (version + digest).
2. Không bản nào lên production nếu chưa chứng minh được là **không tệ hơn bản hiện tại** (eval gate).
3. Mọi quyết định (cho lên, chặn, tạm dừng, ép lên, quay lại) đều **được ghi lại** (audit log).
4. Khi có sự cố thì **tìm được nguyên nhân bằng trace** và **quay lại bản tốt trong vài giây** (rollback).

Đây là **LLMOps / AgentOps**: áp dụng tư duy DevOps (CI/CD, versioning, monitoring, rollback) cho ứng dụng dùng LLM.

**Ý quan trọng nhất của lab:** với app AI, "code" không chỉ là file `.py`. **Prompt, tên model, temperature, tool schema** cũng là thứ quyết định hành vi. Đổi một con số temperature có thể làm hỏng hệ thống y như sửa sai một dòng code. Vì vậy chúng cũng phải được version hóa, kiểm thử và phát hành có kiểm soát.

---

## 2. Bài lab gồm những phần nào?

| Phần | Tên | Việc phải làm | File sửa |
|---|---|---|---|
| **CP0** | Chuẩn bị | Cài môi trường, điền MSSV vào `student.yaml`, tạo `.env` | `student.yaml`, `.env` |
| **CP1** | Trace agent Google ADK | Điền TODO 2–7 để gửi trace của một agent Gemini lên Langfuse | `src/part1_adk_tracing.py` |
| **CP2** | Release unit + baseline | Viết hàm `compute_digest`, đăng ký v1, đo chất lượng v1, tìm field yếu nhất | `src/lab/bundle.py` |
| **CP3** | Eval gate | Viết hàm `decide` trả về PASS / FAIL / INCONCLUSIVE | `src/lab/gate.py` |
| **CP4** | Candidate + phát hành | Viết `decide_and_record`, tự thiết kế `v2.yaml` tốt hơn v1, đưa v2 lên production | `src/lab/release.py`, `release/bundles/v2.yaml` |
| **CP5** | Sự cố hotfix | Bản hotfix lỗi của đồng nghiệp: chặn nó, tìm nguyên nhân, bị ép override, rồi rollback | (chỉ chạy lệnh) |
| **B1** (bonus) | Canary sticky | Viết `assign`, `abort` cho router canary + tự viết test | `src/lab/canary.py`, `tests/test_my_canary.py` |
| **B2** (bonus) | Drift | Viết hàm `psi` đo độ lệch dữ liệu đầu vào | `src/lab/drift.py` |
| **Báo cáo** | | Điền báo cáo cá nhân, dẫn số liệu và trace của chính mình | `report/individual/<MSSV>_<HoTen>.md` |

### Luồng tổng thể

```text
 v1.yaml ──init──► registry: v1 [production]
                       │
                       ▼ eval (baseline)          ← CP2: đo v1, tìm điểm yếu (priority)
                       │
 v2.yaml ──release──► eval v1 + eval v2 ──► GATE ──► PASS ──► production = v2     ← CP4
                                             │
 v3-hotfix ──release──► ...──────────────► FAIL ──► BLOCKED (production giữ v2)    ← CP5
                                             │
                     --override + reason + ticket ──► OVERRIDE-PROMOTED (prod = v3)
                                                              │
                                    eval production → thấy regression
                                                              │
                                    rollback --to-version 2 ──► production = v2
```

---

## 3. Mỗi phần cần làm gì? (chi tiết)

### CP0 — Chuẩn bị
- Tạo virtualenv, `pip install -r requirements.txt`.
- Điền `student_id` trong `student.yaml`. Bộ 20 ticket và lỗi ở CP5 được **chọn theo MSSV**, nên mỗi người có số liệu khác nhau và không chép bài của nhau được.
- Copy `.env.example` thành `.env`, điền key Langfuse (bắt buộc để có trace) và key Gemini (chỉ dùng ở CP1).
- **Cần hiểu:** mock LLM là *deterministic* (cùng input luôn ra cùng output), nên coach chạy lại với MSSV của bạn sẽ ra đúng số bạn nộp. Report bị sửa tay sẽ bị phát hiện.

### CP1 — Trace một agent Google ADK
- Bật instrumentation OpenTelemetry cho ADK, tạo agent chào hỏi dùng tool `say_hello`, đặt tên, tag và metadata cho trace, nối pipeline 2 agent `researcher → writer`, gắn score phản hồi người dùng vào trace.
- **Mục đích:** nhìn tận mắt một trace trông như thế nào: span của agent, span của LLM call, span của tool call, token, chi phí, score.
- **Cần hiểu:** vì sao phải dùng `run_async()` (xem định nghĩa *Context propagation* ở mục 4).

### CP2 — Release unit có digest + baseline
- Viết `compute_digest`: băm các trường `model`, `params`, `prompt`, `tools` thành chuỗi `sha256:xxxxxxxxxxxxxxxx`.
- `init`: đăng ký v1 vào registry và gắn nhãn `production`.
- `eval --label production`: chạy v1 trên 20 ticket, có metric baseline.
- Tìm field yếu nhất (category / priority / escalate).
- Thử sửa `v1.yaml` rồi chạy lại: hệ thống báo lỗi vì digest không khớp registry. **Version là bất biến.**

### CP3 — Eval gate
- Viết `decide(baseline, candidate, policy)`:
  1. Kiểm tra **đủ bằng chứng** chưa (đủ metric, đủ số mẫu, đủ tỉ lệ đã chấm). Chưa đủ → **INCONCLUSIVE**.
  2. Đủ rồi thì tính 5 check. Có check hỏng → **FAIL**, không có → **PASS**.
- Thử 2 tình huống: chạy chỉ 10 ticket → INCONCLUSIVE; v1 đổi temperature → FAIL hoặc PASS.

### CP4 — Candidate và phát hành
- Viết `decide_and_record`: dựa vào kết quả gate để promote / block / pause / override, rồi ghi audit.
- Tự viết `v2.yaml` sửa đúng điểm yếu tìm thấy ở CP2.
- `ci` để thử, `release --judge-timeout 0.3` → PAUSED, `release` → PROMOTED.
- Tạo Pull Request trên GitHub → workflow `eval-gate` chạy → check xanh.

### CP5 — Sự cố hotfix
- `make-fault` sinh `v3-hotfix.yaml` (mỗi MSSV một lỗi khác nhau).
- Gate phải BLOCK nó. Dùng `diff`, report gate và trace để tìm nguyên nhân gốc.
- Bị ép lên → dùng override có tên, lý do và mã ticket.
- Quan sát production thấy tụt → rollback về v2.

### B1 — Canary sticky
- Router chia người dùng: X% dùng bản mới (canary), còn lại dùng bản cũ (stable). Mỗi session (ticket) **chỉ được gán một lần** rồi giữ nguyên.

### B2 — Drift
- Tính PSI giữa phân phối category của dữ liệu thường và dữ liệu mùa cao điểm.

---

## 4. Từ điển định nghĩa

Các khái niệm được nhóm theo chủ đề, mỗi khái niệm gồm: nó là gì, ví dụ đời thường, và vị trí trong lab.

### 4.1. Nhóm "Ops" tổng quát

**DevOps**
Văn hóa và công cụ giúp đưa code từ máy lập trình viên lên production nhanh và an toàn: tự động test, tự động deploy, giám sát, rollback.

**MLOps**
DevOps cho mô hình machine learning: version hóa dữ liệu và model, đánh giá model trước khi deploy, theo dõi model khi chạy thật.

**LLMOps**
MLOps cho ứng dụng dùng LLM (ChatGPT, Gemini, Claude...). Điểm khác: ta thường **không train model**, mà thay đổi hành vi qua **prompt, tham số, tool**. Vì vậy thứ cần version hóa là "cấu hình quanh model".

**AgentOps**
LLMOps cho **agent**, tức LLM có thể tự gọi tool, gọi agent khác và chạy nhiều bước. Khó hơn vì một yêu cầu sinh ra nhiều bước, nên cần **trace** để biết từng bước đã làm gì.

**Production**
Môi trường chạy thật, phục vụ khách hàng thật. Sai ở đây thì khách hàng chịu ảnh hưởng.

### 4.2. Nhóm LLM

**LLM (Large Language Model)**
Mô hình ngôn ngữ lớn: nhận văn bản và sinh văn bản. Trong lab có 2 model giả lập: `logix-mini` (rẻ, nhanh) và `logix-pro` (đúng hơn một chút nhưng đắt khoảng 16 lần, chậm hơn khoảng 3 lần).

**Mock LLM (LLM giả lập)**
File `src/lab/mock_llm.py` **không gọi AI thật**. Nó dùng công thức để mô phỏng hành vi của LLM:
- Prompt có định nghĩa category, luật P1/P2/P3, luật escalate, ví dụ → trả lời đúng hơn.
- Temperature cao → sai nhiều hơn, quá 1.0 → bắt đầu hỏng JSON.
- `max_tokens` quá nhỏ → output bị cắt → JSON hỏng.
- Tool schema sai tên tham số → tool error.

Ưu điểm: miễn phí, không cần API key, kết quả cố định để chấm lại.

**Deterministic (tất định)**
Cùng input luôn cho cùng output. Mock LLM dùng `random.Random(ticket_id + key)`, tức hạt giống ngẫu nhiên cố định theo ticket. LLM thật thì *không* tất định, nên ngoài đời phải chạy nhiều lần và lấy nhiều mẫu.

**Prompt**
Đoạn hướng dẫn gửi cho LLM ("Bạn là trợ lý vận hành... trả về JSON..."). Prompt tốt thì AI trả lời đúng hơn.

**Temperature**
Tham số "độ ngẫu nhiên / sáng tạo" của LLM, thường từ 0 đến 2.
- Thấp (0–0.3): trả lời ổn định, ít bất ngờ. Phù hợp với phân loại.
- Cao (> 1): sáng tạo, đa dạng nhưng dễ sai và dễ sinh output sai định dạng.
- Trong lab, hotfix CP5 đặt temperature = 1.3, quá cao với tác vụ phân loại.

**max_tokens**
Giới hạn độ dài output. Đặt quá nhỏ thì câu trả lời bị cắt giữa chừng (`finish_reason = "length"`), JSON bị thiếu dấu `}` nên hỏng.

**Token**
Đơn vị văn bản mà LLM xử lý (khoảng 3–4 ký tự). Chi phí LLM tính theo số token vào (input/prompt) và ra (output).

**Tool / Function calling**
LLM có thể "gọi hàm" bên ngoài, ví dụ `lookup_order(order_id)` để tra trạng thái đơn hàng.

**Tool schema**
Mô tả tên tool và tham số của nó, để LLM biết cách gọi. Nếu schema ghi `orderId` mà backend cần `order_id`, mọi lần gọi đều lỗi `400 Bad Request`. Đây là một trong các lỗi có thể xuất hiện ở CP5.

**JSON valid**
Output của LLM có parse được thành JSON không. Ví dụ hỏng: `"priority": P3"`, thiếu dấu `"` mở.

**Agent**
Chương trình dùng LLM để tự quyết định bước tiếp theo, gọi tool và trả lời. Ở CP1 dùng framework **Google ADK** (Agent Development Kit) để tạo agent.

**Multi-agent pipeline / Workflow**
Nhiều agent nối với nhau, ví dụ `researcher` tìm thông tin rồi `writer` viết tóm tắt. Agent sau đọc kết quả của agent trước qua **session state** (`output_key` lưu, `{placeholder}` trong instruction đọc ra).

### 4.3. Nhóm Version, Registry, Release unit (CP2)

**Release unit (đơn vị phát hành)**
"Gói" mọi thứ quyết định hành vi của AI: model + params + prompt + tools. Thay vì phát hành từng thứ lẻ, ta phát hành **cả gói**. Trong lab, đó là một file YAML trong `release/bundles/`.

**Config bundle**
Tên gọi khác của release unit: một file cấu hình gói đủ mọi thứ (`v1.yaml`, `v2.yaml`...).

**Pinned fields**
Các trường "bị ghim", tức là quyết định hành vi: `model`, `params`, `prompt`, `tools`. Chỉ các trường này đi vào digest. Các trường mô tả như `name`, `description`, `commit_message` **không** vào digest, vì sửa lời mô tả không làm AI hoạt động khác.

**Hash / SHA-256**
Hàm biến dữ liệu bất kỳ thành một chuỗi "vân tay" cố định độ dài. Thay đổi 1 ký tự thì vân tay khác hoàn toàn. SHA-256 là thuật toán băm phổ biến.

**Digest (content hash)**
Vân tay của bundle: `sha256:` + 16 ký tự hex đầu, ví dụ `sha256:417e8368e80dc27a`. Hai bundle có cùng digest thì hành vi giống hệt nhau.

**Canonical JSON (chuẩn hóa)**
Trước khi băm, ta chuyển dữ liệu thành JSON với key được sắp xếp (`sort_keys=True`). Nhờ vậy `{a:1, b:2}` và `{b:2, a:1}` ra cùng digest. Thứ tự viết trong file không quan trọng, nội dung mới quan trọng.

**Registry (sổ đăng ký)**
File `release/registry.json` lưu danh sách các version đã đăng ký (v1, v2, v3...), digest của từng version, và nhãn đang trỏ đi đâu.

**Version bất biến (immutable)**
Đã đăng ký v1 với digest X thì v1 **mãi mãi** là X. Muốn thay đổi thì tạo v2 mới. Lý do: nếu v1 bị sửa âm thầm thì rollback về "v1" sẽ không còn khôi phục đúng thứ đã từng chạy.

**Label / Alias / Nhãn di động**
Tên trỏ tới một version, ví dụ `production → v2`. Nhãn **di chuyển được**: promote là dời nhãn sang version mới, rollback là dời nhãn về version cũ. So sánh dễ nhớ: version là *căn nhà*, nhãn là *biển "nhà đang ở"* có thể gỡ ra cắm sang nhà khác.

**Baseline**
Bản đang chạy production, dùng làm mốc để so sánh. Bản mới phải "không tệ hơn baseline".

**Candidate**
Bản đề xuất muốn đưa lên production (v2, v3-hotfix...).

### 4.4. Nhóm Evaluation và Gate (CP3)

**Offline eval (đánh giá ngoại tuyến)**
Chạy bundle trên bộ ticket có sẵn **đáp án đúng** (gold label) rồi chấm điểm, trước khi cho khách hàng dùng.

**Gold label**
Đáp án chuẩn do con người gán cho mỗi ticket (`"gold": {"category": ..., "priority": ..., "escalate": ...}`).

**Judge / Judge coverage**
"Judge" là bộ chấm điểm (ngoài đời thường là người hoặc một LLM khác chấm). *Judge coverage* = tỉ lệ ticket đã được chấm xong. Lab giả lập judge chưa chấm xong bằng `--judge-timeout 0.3` (30% ticket không được chấm).

**Các metric trong report**

| Metric | Ý nghĩa |
|---|---|
| `n` | Số ticket đã chạy |
| `scored` | Số ticket đã được chấm |
| `judge_coverage` | `scored / n` |
| `category_acc`, `priority_acc`, `escalate_acc` | Tỉ lệ đúng của từng trường |
| `score` | Trung bình 3 accuracy trên |
| `json_valid_rate` | Tỉ lệ output là JSON hợp lệ |
| `tool_error_rate` | Tỉ lệ lần gọi tool bị lỗi (trên các ticket cần tra cứu) |
| `p95_latency_ms` | Độ trễ percentile 95 |
| `cost_per_item_usd` | Chi phí trung bình mỗi ticket |

**Accuracy**
Tỉ lệ dự đoán đúng. `priority_acc = 0.6` nghĩa là 60% ticket được gán priority đúng.

**Latency / p95 latency**
Latency là thời gian phản hồi. **p95** là giá trị mà 95% request nhanh hơn nó. Dùng p95 thay cho trung bình vì trung bình che mất những request rất chậm mà khách vẫn gặp.

**Eval gate (cổng đánh giá)**
"Cửa kiểm soát" tự động: candidate chỉ được đi tiếp nếu đủ bằng chứng là nó không tệ hơn baseline. Gate trả lời câu hỏi *"có đủ bằng chứng để cho bản này đi tiếp chưa?"*, không chỉ *"điểm có trên ngưỡng không?"*.

**Policy (chính sách gate)**
File `release/policy.yaml` chứa các ngưỡng. Policy cũng có version (`gate-v1`): đổi ngưỡng thì phải tăng version để biết quyết định cũ dùng luật nào.

**PASS / FAIL / INCONCLUSIVE**
- **PASS:** đủ bằng chứng và cả 5 check đạt → được promote.
- **FAIL:** đủ bằng chứng nhưng có check hỏng → bị chặn (*blocked*).
- **INCONCLUSIVE (chưa kết luận được):** **thiếu bằng chứng** (quá ít mẫu, judge chưa chấm đủ, thiếu metric) → tạm dừng (*paused*).
- **Vì sao INCONCLUSIVE ≠ PASS:** "không thấy lỗi" khác với "chứng minh được là không lỗi". Chỉ chạy 10 ticket mà thấy điểm cao có thể là may mắn. Coi INCONCLUSIVE là PASS tức là cho bản chưa kiểm chứng lên production.
- **Vì sao INCONCLUSIVE ≠ FAIL:** bản đó có thể tốt, chỉ là chưa đủ dữ liệu. Cách xử lý là chạy thêm hoặc chờ judge, không phải sửa bundle.

**Ngưỡng tuyệt đối (absolute threshold)**
So với một con số cố định, ví dụ `json_valid_rate ≥ 0.95`, `tool_error_rate ≤ 0.05`.

**Ngưỡng tương đối (relative threshold)**
So với baseline:
- `score_drop = baseline.score − candidate.score ≤ 0.02`: không được tụt quá 2 điểm phần trăm.
- `p95_latency_ratio = cand.p95 / base.p95 ≤ 1.3`: không chậm hơn quá 30%.
- `cost_ratio = cand.cost / base.cost ≤ 2.0`: không đắt hơn quá 2 lần.

**Vì sao score so với baseline mà không dùng ngưỡng tuyệt đối:** giả sử ngưỡng tuyệt đối là "score ≥ 70%" và production đang 95%. Một bản mới đạt 90% vẫn vượt ngưỡng, nhưng thực chất đã **tụt 5 điểm**, tức khách hàng nhận chất lượng kém hơn. Chỉ so với baseline mới bắt được kiểu "tụt vài điểm nhưng vẫn trên ngưỡng".

**Regression (thoái lui)**
Bản mới làm tệ đi thứ trước đó đang tốt.

### 4.5. Nhóm Release, Audit, Rollback (CP4, CP5)

**Promote**
Đưa candidate lên production bằng cách dời nhãn `production` sang version của candidate.

**Block (chặn)**
Gate FAIL → không đụng tới production.

**Pause (tạm dừng)**
Gate INCONCLUSIVE → không đụng tới production, chờ thêm bằng chứng.

**Override (ghi đè khẩn cấp)**
Ép promote dù gate không PASS (ví dụ Sales ép). Phải dùng **đường override có tên** nằm trong `allowed_overrides` (ở đây là `emergency-promotion-v1`) và **bắt buộc có lý do và mã ticket sự cố**. Thiếu một trong các thứ đó → `ValueError`, không promote, không ghi audit.

**Audit log / Audit trail (nhật ký kiểm toán)**
File `release/audit_log.jsonl`, mỗi dòng là một JSON ghi lại: ai, lúc nào, làm gì, bản nào, gate nói gì, bằng chứng ở đâu, production sau đó là bản nào. Đặc điểm là **append-only** (chỉ ghi thêm, không sửa dòng cũ), để truy vết được về sau.

**JSONL**
"JSON Lines": mỗi dòng của file là một JSON độc lập.

**Rollback**
Quay về version cũ khi bản mới gây sự cố. Ở đây rollback **chỉ là dời nhãn** `production` về v2: không build lại, không deploy lại, không chạy eval, nên mất chưa tới 1 giây. Làm được nhanh như vậy là nhờ version bất biến: v2 vẫn còn nguyên trong registry.

**Hotfix**
Bản sửa nóng, thường làm gấp. Trong lab, hotfix của đồng nghiệp có commit message nghe hợp lý ("Tăng độ sáng tạo cho phần summary gửi khách") nhưng thực ra đẩy temperature lên 1.3 và gây lỗi.

**Root cause (nguyên nhân gốc)**
Thay đổi cụ thể gây ra lỗi. Chuỗi bằng chứng chuẩn: **diff** (trường nào đổi) → **trace** (biểu hiện trên từng ticket) → **gate** (metric nào hỏng, bao nhiêu so với ngưỡng).

**CI/CD**
*Continuous Integration / Continuous Delivery*: mỗi khi có thay đổi (Pull Request), hệ thống tự động chạy test và kiểm tra.

**GitHub Actions**
Dịch vụ CI của GitHub. File `.github/workflows/eval-gate.yml` khai báo: khi PR thêm hoặc sửa bundle → chạy `pytest` + `python src/run.py ci --candidate <bundle>`. Exit code 0 (PASS) → check xanh. Exit code 1 (FAIL) hoặc 2 (INCONCLUSIVE) → check đỏ, chặn merge.

**Pull Request (PR)**
Yêu cầu gộp nhánh code vào `main`. Có check đỏ thì không nên merge.

**Exit code**
Mã trả về khi chương trình kết thúc. 0 = thành công, khác 0 = có vấn đề. CI dựa vào exit code để quyết định xanh hay đỏ.

### 4.6. Nhóm Observability / Tracing (CP1, CP2, CP5)

**Observability (khả năng quan sát)**
Khả năng hiểu hệ thống đang làm gì từ bên ngoài, qua log, metric và trace.

**Trace**
Toàn bộ hành trình của **một request**. Ví dụ ticket T002: LLM nhận prompt → gọi tool `lookup_order` → trả JSON. Trace giúp trả lời "vì sao ticket này sai?".

**Span / Observation**
Một bước trong trace (một lần gọi LLM, một lần gọi tool...). Các span lồng nhau tạo thành **cây span**. Langfuse gọi span là *observation*. Loại `generation` là span của LLM call (có model, token, cost), loại `tool` là span của tool call.

**OpenTelemetry (OTel)**
Chuẩn mở để thu thập trace, metric và log, không phụ thuộc nhà cung cấp. **OTel GenAI** là bộ quy ước riêng cho AI (tên thuộc tính như model, token...).

**Instrumentation**
Gắn code đo đạc vào thư viện để tự sinh span. `GoogleADKInstrumentor().instrument()` làm mọi agent, LLM và tool call của ADK tự động sinh span mà không phải sửa code agent.

**Langfuse**
Nền tảng quan sát cho ứng dụng LLM: xem trace, lọc theo version, tag, user, gắn score, quản lý prompt. Trong lab, mỗi trace mang `version = v2-096363e9`, nên lọc được đúng các trace của một bundle.

**Trace attributes: name, tag, metadata, version, user_id, session_id**
Các nhãn gắn vào trace để lọc và tìm kiếm. Ví dụ ở CP1, trace tên `hello-agent-request`, tag `google-adk`, `cookbook`, metadata `example = named-trace`.

**Score**
Điểm gắn vào một trace, ví dụ `user-feedback = 1` khi người dùng bấm thumbs-up, hoặc `field_accuracy` do eval chấm. Kiểu `NUMERIC` là kiểu số.

**Trace ID**
Mã định danh duy nhất của một trace. CP1 Example 4 **tạo trước** trace id (`Langfuse.create_trace_id()`) để sau đó gắn score đúng vào trace đó.

**Context propagation (truyền ngữ cảnh), giải thích câu hỏi `run_async()`**
`propagate_attributes(...)` lưu tên, tag và metadata vào **context** của OTel. Context này là `contextvars` của Python, gắn với luồng (thread) và task async hiện tại. Mọi span sinh ra **trong cùng context** sẽ thừa hưởng các thuộc tính đó.
- `runner.run()` (bản đồng bộ) của ADK, xem trong mã nguồn `google.adk.runners.Runner.run`, thực chất tạo **một thread nền mới với event loop riêng** để chạy `run_async`. Thread mới không mang context của `with propagate_attributes(...)`, nên span sinh ra **mất** tên, tag và metadata.
- `runner.run_async()` chạy **ngay trong cùng task async**, nên context được giữ và span nhận đủ thuộc tính.

### 4.7. Nhóm Canary và Drift (Bonus)

**Canary release**
Cho bản mới chạy với một phần nhỏ người dùng trước (5% → 25% → 50% → 100%). Nếu có vấn đề thì chỉ ít người bị ảnh hưởng. Tên gọi lấy từ chim hoàng yến mà thợ mỏ mang xuống hầm để phát hiện khí độc sớm.

**Stable**
Bản ổn định hiện tại (production).

**Session / Sticky session**
Một ticket hỗ trợ là một cuộc hội thoại nhiều lượt (session). *Sticky* nghĩa là session đã được gán bản nào thì **giữ nguyên bản đó tới hết**. Nếu không sticky, khi tăng canary từ 5% lên 25%, một khách đang nói chuyện giữa chừng có thể bị đổi sang bot khác, và câu trả lời trở nên mâu thuẫn.

**Bucket / hash ổn định**
`bucket(session_id)` = hash(session_id) % 100, cho ra một số 0..99 cố định. Session có bucket < canary_percent thì vào canary.
- **Vì sao hash ổn định vẫn chưa đủ:** hash cố định nhưng *tỉ lệ thay đổi*. Session có bucket = 10: lúc 5% thì là stable (10 ≥ 5), lúc tăng lên 25% thì thành canary (10 < 25). Nếu mỗi lượt lại tính lại theo tỉ lệ hiện tại, session này bị đổi bundle giữa chừng. Vì vậy phải **lưu lại** cohort ở lần gán đầu tiên (`self.assignments`).

**Abort / Drain**
Analyzer báo canary lỗi → *abort*: đưa tỉ lệ về 0, session mới đi stable. Các session canary đang mở được trả về danh sách để *drain* (xử lý cho xong hoặc chuyển dần) có kiểm soát, không cắt ngang.

**Data drift (trôi dữ liệu)**
Dữ liệu đầu vào thay đổi theo thời gian dù model không đổi. Ví dụ mùa cao điểm lễ Tết thì ticket "giao trễ" tăng vọt. Metric production có thể đổi theo dù bundle giữ nguyên.

**PSI (Population Stability Index)**
Chỉ số đo độ lệch giữa hai phân phối:

```text
PSI = Σ (a_k − e_k) · ln(a_k / e_k)
```

Trong đó `e_k` là tỉ lệ category k trong dữ liệu chuẩn (expected), `a_k` là tỉ lệ trong dữ liệu mới (actual). `eps` dùng để tránh chia cho 0 hoặc lấy ln(0).

Quy ước: **< 0.1 ổn định** (stable), **0.1–0.2 theo dõi** (watch), **> 0.2 drift đáng kể**.

---

## 5. Những file KHÔNG được sửa (quan trọng khi nộp)

`src/lab/mock_llm.py`, `evaluate.py`, `data/`, `release/policy.yaml`, `release/bundles/v1.yaml`, `tests/test_public.py`, `tests/conftest.py`, và mọi file JSON do CLI sinh ra (`submission/reports/*.json`, `release/registry.json`, `release/audit_log.jsonl`). Coach so hash với đề gốc và chạy lại report bằng MSSV. Muốn làm lại thì **chạy lại lệnh**, không sửa tay.
