# Tổng kết lab Day26: mục đích và những gì đã làm

> Ghi chú để ôn lại sau. Định nghĩa các thuật ngữ nằm ở [01_PHAN_TICH_LAB_VA_DINH_NGHIA.md](01_PHAN_TICH_LAB_VA_DINH_NGHIA.md). Báo cáo nộp nằm ở [report/individual/2A202604029_TranVietAnh.md](../report/individual/2A202604029_TranVietAnh.md).

---

## 1. Mục đích tổng quát của lab

**Biến việc thay đổi một ứng dụng AI từ "sửa tay rồi cầu may" thành một quy trình phát hành có kiểm soát, có bằng chứng và quay lui được.**

Cụ thể, lab giúp bạn tự tay xây 5 mảnh ghép của LLMOps:

| # | Mảnh ghép | Trả lời câu hỏi | Ở lab là |
|---|---|---|---|
| 1 | **Release unit có digest** | "Production đang chạy *chính xác* cái gì?" | `bundle.py` → `compute_digest`, `registry.json` |
| 2 | **Eval gate so với baseline** | "Bản mới có đủ bằng chứng là không tệ hơn không?" | `gate.py` → `decide` |
| 3 | **Promote / block / pause / override + audit** | "Ai cho lên, vì sao, dựa trên bằng chứng nào?" | `release.py` → `decide_and_record`, `audit_log.jsonl` |
| 4 | **CI chặn PR** | "Có cách nào để bản lỗi không thể merge được?" | `.github/workflows/eval-gate.yml` |
| 5 | **Trace + rollback** | "Lỗi ở đâu? Quay lại bản tốt mất bao lâu?" | Langfuse trace theo `version`, lệnh `rollback` |

Bài học cốt lõi: **với ứng dụng LLM, prompt, model, temperature và tool schema chính là "code"**. Chúng cần được version hóa, test và phát hành có cổng kiểm soát, giống hệt code.

---

## 2. Những gì đã làm, theo từng bước

### CP0 — Chuẩn bị
- Tạo virtualenv `.venv` bằng Python 3.11.9, cài `requirements.txt` (google-adk 2.16.1, langfuse 4.18.0).
- `student.yaml` → `student_id: 2A202604029`. Bộ ticket của bạn: `ds-efa9cb5ca6` (20 ticket).
- Chưa có `.env` (không có key) → mọi lần chạy dùng `--no-trace`.

### CP1 — Trace agent ADK (code đã xong, **chưa chạy**)
File `src/part1_adk_tracing.py`, chỉ sửa ở các dòng có dấu `<--`:

| TODO | Đã điền | Ý nghĩa |
|---|---|---|
| 2 | `GoogleADKInstrumentor().instrument()` | Bật OTel: mọi agent/LLM/tool call tự thành span |
| 3 | instruction "Always greet... calling `say_hello`", `tools=[say_hello]` | Đăng ký tool cho agent |
| 4 | `"hello-agent-request"`, `["google-adk","cookbook"]`, `{"example":"named-trace"}` | Đặt tên, tag, metadata để lọc trace |
| 5 | `output_key="research_facts"`, `{research_facts}` trong writer, `edges=[("START", researcher, writer)]` | Pipeline 2 agent truyền dữ liệu qua session state |
| 6 | `Langfuse.create_trace_id()` | Tạo trước trace id |
| 7 | `create_score(name="user-feedback", value=1, data_type="NUMERIC", comment=...)` | Gắn feedback người dùng vào đúng trace |

### CP2 — Release unit + baseline
- **Code `compute_digest`:** lọc 4 trường pinned → `json.dumps(sort_keys=True)` → SHA-256 → `"sha256:" + 16 hex`.
- `init` → v1 = `sha256:417e8368e80dc27a`, nhãn `production`.
- Baseline v1: **score 68.3%** [cat 80%, **pri 60%** ← yếu nhất, esc 65%], json_valid 95%, p95 1082 ms, cost $0.000064.
- Thử sửa `v1.yaml` (temperature 0.3) → CLI từ chối vì digest lệch (`f749318531a3be89` ≠ `417e8368e80dc27a`) → đã hoàn tác.

### CP3 — Eval gate
- **Code `decide`:** (1) kiểm tra bằng chứng cho cả 2 phía → thiếu thì INCONCLUSIVE; (2) tính đủ 5 check; (3) có check hỏng → FAIL, ngược lại PASS.
- Lần 1: v1 chỉ 10 ticket → **INCONCLUSIVE** (`n=10 < 15`).
- Lần 2: `scratch/v1-temp.yaml` (temperature 0.8) → **FAIL** chỉ vì `score_drop = 0.05 > 0.02`. Mọi ngưỡng tuyệt đối đều đạt. Đây chính là kiểu lỗi "tụt vài điểm nhưng vẫn trên ngưỡng".

### CP4 — Candidate và phát hành
- **Code `decide_and_record`:** validate override trước → register → chọn action → dời nhãn nếu promote → ghi 1 dòng audit.
- **`v2.yaml`:** chỉ sửa prompt: thêm luật `P1:/P2:/P3:`, luật escalate, 1 ví dụ.
- Kết quả: **score 68.3% → 86.7%**, priority 60 → 85%, escalate 65 → 85%, category 80 → 90%. Cost ×1.34 (giới hạn ×2.0), p95 ×1.06 (giới hạn ×1.3).
- `release --judge-timeout 0.3` → **PAUSED** (`rel-21b32bb12f`, coverage 75% < 90%).
- `release` → **PROMOTED** (`rel-5fb122a192`), production = v2.

### CP5 — Sự cố hotfix
- `make-fault` → `v3-hotfix.yaml`: **temperature 0.2 → 1.3**, commit message "Tăng độ sáng tạo cho phần summary gửi khách".
- Gate **FAIL** → **BLOCKED** (`rel-2d77a592b9`): json_valid 0.85 < 0.95 và score_drop 0.283 > 0.02.
- Bằng chứng: T002, T024 bị hỏng JSON (`"priority": P3"`), 10/20 ticket xấu đi.
- Override `emergency-promotion-v1`, ticket `INC-2604` → **OVERRIDE-PROMOTED** (`rel-2aeb036ae0`).
- `eval --label production` → thấy production tụt còn 58.3%.
- `rollback --to-version 2` → **ROLLED-BACK** (`rel-50ac08a102`) trong 0.83 giây.

### B1 — Canary sticky
- `assign`: session đã gán thì trả lại cohort cũ; session mới thì `canary` nếu chưa abort và `bucket < percent`.
- `abort`: `aborted=True`, percent=0, trả danh sách session canary đã sắp xếp.
- `tests/test_my_canary.py`: 4 test. Đã kiểm chứng test chính **fail** nếu `assign` bốc thăm lại mỗi lượt.

### B2 — Drift
- `psi`: Σ (a−e)·ln(a/e) trên hợp các key, có eps.
- PSI = **0.3464 → drift**. Trên dữ liệu peak, v2 (không đổi gì) có json_valid tụt 95 → 90%, dưới ngưỡng 0.95.

### Kiểm tra cuối
- `pytest -q` → **13 passed** (9 công khai + 4 của bạn).
- Đã tự kiểm tra thêm các trường hợp biên mà test ẩn có thể chấm: thiếu metric, giá trị None, baseline p95 = 0, FAIL kèm thiếu mẫu (phải ra INCONCLUSIVE), giá trị đúng bằng ngưỡng, 5 check hỏng cùng lúc, override sai tên hoặc reason rỗng (không ghi audit, không promote).
- `status`: production = v2; audit có đủ `paused`, `promoted`, `blocked`, `override-promoted`, `rolled-back`.

---

## 3. Danh sách file đã thay đổi hoặc tạo mới

| File | Loại |
|---|---|
| `student.yaml` | Sửa (MSSV) |
| `src/part1_adk_tracing.py`, `src/lab/bundle.py`, `gate.py`, `release.py`, `canary.py`, `drift.py` | Sửa (TODO) |
| `release/bundles/v2.yaml` | Tạo (bạn thiết kế) |
| `release/bundles/v3-hotfix.yaml` | Do CLI sinh, **không sửa** |
| `release/registry.json`, `release/audit_log.jsonl` | Do CLI sinh, **không sửa** |
| `scratch/v1-temp.yaml` | Bundle thử CP3 |
| `submission/reports/*.json` | Do CLI sinh, **không sửa** |
| `submission/evidence/*.txt` | Log các lệnh |
| `tests/test_my_canary.py` | Test bonus B1 |
| `report/individual/2A202604029_TranVietAnh.md` | Báo cáo (đổi tên từ `MSSV_HoTen.md`) |
| `notes/*.md` | Ghi chú học tập này |

---

## 4. Việc BẠN còn phải làm (cần key và tài khoản của bạn)

Lab yêu cầu *"lần chạy dùng làm bằng chứng phải có trace"*. Các lần chạy hiện tại là offline, nên cần chạy lại có trace. Số liệu sẽ **giống hệt** (mock deterministic), chỉ `release_id` và `trace_id` đổi.

### Bước A — Tạo `.env`
```powershell
Copy-Item .env.example .env   # rồi điền LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL, GOOGLE_API_KEY
.\.venv\Scripts\Activate.ps1
```

### Bước B — CP1
```powershell
python src/part1_adk_tracing.py
```
Chụp 4 trace trên Langfuse (Example 1 có span tool, `hello-agent-request`, `research-pipeline`, `adk-request` có score) → lưu `submission/evidence/cp1-*.png`.

### Bước C — Chạy lại CP2–CP5 có trace, đúng thứ tự PR
```powershell
# C1. Xóa kết quả offline (đều là file do CLI sinh, sẽ được sinh lại)
Remove-Item release/registry.json, release/audit_log.jsonl, release/bundles/v3-hotfix.yaml
Remove-Item submission/reports/*.json
Move-Item release/bundles/v2.yaml scratch/v2.keep.yaml   # tạm cất v2 để PR "thêm" nó

# C2. CP2 + CP3
python src/run.py init
python src/run.py eval --label production
python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10.json
python src/run.py eval --bundle scratch/v1-temp.yaml --out submission/reports/eval-scratch-v1-temp.json
python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json
python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-scratch-v1-temp.json
#   → trên Langfuse lọc version "v1-417e8368", mở trace T002, T005 (priority sai), chụp ảnh

# C3. Commit lên main (production = v1 trong registry) và push
git add -A; git commit -m "CP0-CP3: digest, gate, release code + baseline v1"; git push

# C4. PR thêm v2 → check xanh
git checkout -b cp4-v2
Move-Item scratch/v2.keep.yaml release/bundles/v2.yaml
git add release/bundles/v2.yaml; git commit -m "v2: luat priority/escalate + vi du"; git push -u origin cp4-v2
#   → mở PR trên GitHub, chờ check eval-gate XANH, chụp ảnh

# C5. Phát hành v2 rồi merge
python src/run.py release --candidate release/bundles/v2.yaml --judge-timeout 0.3   # PAUSED
python src/run.py release --candidate release/bundles/v2.yaml                       # PROMOTED
git add -A; git commit -m "CP4: release v2 (paused, promoted)"; git push
#   → merge PR trên GitHub, rồi: git checkout main; git pull

# C6. PR hotfix → check đỏ (KHÔNG merge)
python src/run.py make-fault
git checkout -b cp5-hotfix
git add release/bundles/v3-hotfix.yaml; git commit -m "hotfix cua dong nghiep"; git push -u origin cp5-hotfix
#   → mở PR, chờ check ĐỎ, chụp ảnh. Không merge.

# C7. Xử lý sự cố (trên main)
git checkout main
git checkout cp5-hotfix -- release/bundles/v3-hotfix.yaml
python src/run.py diff --a release/bundles/v2.yaml --b release/bundles/v3-hotfix.yaml
python src/run.py release --candidate release/bundles/v3-hotfix.yaml                 # BLOCKED
python src/run.py release --candidate release/bundles/v3-hotfix.yaml --override emergency-promotion-v1 --reason "Sales yeu cau len hotfix summary ngay trong toi" --ticket INC-2604
python src/run.py eval --label production
python src/run.py rollback --to-version 2 --reason "v3-hotfix temperature 1.3 lam hong JSON va tut score" --ticket INC-2604
#   → Langfuse: lọc version "cand-b60a38f9", chụp trace T002, T024 (JSON hỏng)

# C8. Bonus + commit cuối
python src/run.py drift
python src/run.py eval --label production --dataset peak
python src/run.py status
git add -A; git commit -m "CP5 + bonus + bao cao"; git push
```

### Bước D — Hoàn thiện báo cáo
- Thay các `<TRACE_ID>`, `<link PR ...>`, release id mới (xem `release/audit_log.jsonl`) và email trong `report/individual/2A202604029_TranVietAnh.md`.
- Bật **Share public** cho các trace được dẫn, hoặc lưu ảnh chụp.
- Kiểm tra `git status` không có `.env`; ảnh không lộ key.
- Nộp link repo lên LMS.

---

## 5. Gợi ý ôn tập: 8 câu cần tự trả lời được

1. Vì sao `description` không nằm trong digest mà `params` thì có?
2. Vì sao version phải bất biến còn nhãn `production` thì di động?
3. INCONCLUSIVE khác FAIL ở đâu? Vì sao không được coi là PASS?
4. Cho ví dụ một bản vượt mọi ngưỡng tuyệt đối nhưng vẫn phải bị chặn. (Đáp: `scratch/v1-temp.yaml`, tụt 5 điểm.)
5. Override cần gì để hợp lệ? Vì sao phải có ticket?
6. Rollback ở lab mất bao lâu và vì sao nhanh hơn deploy lại code?
7. Vì sao `runner.run()` làm mất tag/metadata trên span còn `run_async()` thì không?
8. Vì sao canary phải "nhớ" cohort của từng session thay vì chỉ dùng hash?
