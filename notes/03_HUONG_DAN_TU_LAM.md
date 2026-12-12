# Hướng dẫn chi tiết: những phần bạn cần tự làm

> Code của mọi phần đã xong. Bạn cần tự làm những việc đòi hỏi **key và tài khoản của bạn**: lấy key, chạy CP1, chạy lại CP2–CP5 **có trace**, mở 2 Pull Request, chụp ảnh và cập nhật báo cáo.
>
> Thời gian dự kiến: khoảng 1–1,5 giờ. Làm **đúng thứ tự** từ Bước 1 đến Bước 12.

---

## Tổng quan

| Bước | Việc | Ảnh/bằng chứng tạo ra |
|---|---|---|
| 1 | Lấy key Langfuse + Gemini, tạo `.env` | — |
| 2 | Mở terminal Git Bash, kích hoạt venv, kiểm tra kết nối | — |
| 3 | Chạy CP1 | 4 ảnh `cp1-*.png` |
| 4 | Xóa kết quả offline cũ | — |
| 5 | CP2 + CP3 có trace | log + ảnh `cp2-*.png` |
| 6 | Commit lên `main` | — |
| 7 | PR thêm v2 → check **xanh** | `cp4-pr-green.png` |
| 8 | Merge, phát hành v2 | log + `cp4-trace-v1-vs-v2.png` |
| 9 | PR thêm hotfix → check **đỏ** | `cp5-pr-red.png` |
| 10 | Xử lý sự cố: blocked → override → rollback | log + `cp5-trace-hotfix-*.png` |
| 11 | Bonus + commit cuối | log |
| 12 | Cập nhật báo cáo, share trace, nộp LMS | — |

---

## Bước 1 — Lấy key và tạo file `.env`

### 1a. Key Langfuse (bắt buộc)
1. Vào https://cloud.langfuse.com → **Sign up** (có thể đăng nhập bằng Google/GitHub).
2. Tạo **Organization** (tên tùy ý), sau đó tạo **Project**, ví dụ `day26-lab`.
3. Trong project: **Settings** (bánh răng, góc trái dưới) → **API Keys** → **Create new API keys**.
4. Copy ngay 3 giá trị. Secret key **chỉ hiện một lần**.
   - `Public Key` dạng `pk-lf-...`
   - `Secret Key` dạng `sk-lf-...`
   - `Host`: `https://cloud.langfuse.com` (EU) hoặc `https://us.cloud.langfuse.com` (US), lấy đúng theo màn hình hiển thị.

### 1b. Key Gemini (chỉ dùng cho CP1)
1. Vào https://aistudio.google.com/app/apikey → đăng nhập Google.
2. **Create API key** → copy chuỗi key.

### 1c. Tạo `.env`
Trong VS Code, copy file `.env.example` thành `.env` (cùng thư mục gốc repo), rồi điền:

```env
LANGFUSE_PUBLIC_KEY=pk-lf-xxxxxxxx
LANGFUSE_SECRET_KEY=sk-lf-xxxxxxxx
LANGFUSE_BASE_URL=https://cloud.langfuse.com
GOOGLE_API_KEY=AIzaxxxxxxxx
GEMINI_MODEL=gemini-3.5-flash
LAB_ACTOR=
```

> ⚠️ **Không bao giờ commit `.env`.** File này đã nằm trong `.gitignore`, nhưng trước mỗi lần commit vẫn nên kiểm tra `git status`.

---

## Bước 2 — Mở terminal và kiểm tra kết nối

Nên dùng **Git Bash** trong VS Code, vì lệnh `tee` (vừa in ra màn hình vừa ghi log) hoạt động tốt với tiếng Việt:
VS Code → Terminal → New Terminal → bấm mũi tên `˅` cạnh dấu `+` → chọn **Git Bash**.

```bash
cd "d:/AI20K/K5-Track2-DAY26-TranVietAnh-2A202604029-LLMOps-AgentOps-Release-Observability"
source .venv/Scripts/activate        # dấu nhắc hiện (.venv) là được
python --version                     # Python 3.11.9

# Kiểm tra key Langfuse: phải in ra True
python -c "from dotenv import load_dotenv; load_dotenv('.env'); from langfuse import get_client; print(get_client().auth_check())"
```

Nếu in `False` hoặc báo lỗi: kiểm tra lại key, và xem `LANGFUSE_BASE_URL` có đúng region không (EU hay US).

---

## Bước 3 — CP1: trace agent Google ADK

```bash
python src/part1_adk_tracing.py
```

**Kết quả mong đợi:** in `Langfuse client is authenticated and ready!`, sau đó lần lượt chạy Example 1 → 4, cuối cùng in `Scored trace_id: <mã>`. **Ghi lại mã này.**

**Nếu lỗi:**

| Lỗi | Cách xử lý |
|---|---|
| `429` / `RESOURCE_EXHAUSTED` | Hết quota free. Đợi 1–2 phút rồi chạy lại, hoặc đổi `GEMINI_MODEL` sang model nhẹ hơn trong danh sách của AI Studio |
| `404` / model not found | Đổi `GEMINI_MODEL` sang một model có trong AI Studio |
| `503` | Server Google quá tải, chạy lại sau |
| Vẫn không chạy được | Chụp hoặc copy log (che key), ghi thời điểm vào mục 8 của báo cáo. RULES cho phép chấm riêng phần bị chặn nếu có bằng chứng |

**Chụp 4 ảnh trên Langfuse** (menu **Tracing → Traces**, lọc **User ID = 2A202604029** cho dễ tìm):

| Ảnh | Trace cần mở | Phải thấy gì trong ảnh |
|---|---|---|
| `cp1-trace-example1.png` | Trace của Example 1 (trace sớm nhất trong lần chạy) | Cây span có span **tool `say_hello`** |
| `cp1-trace-named.png` | Trace tên **`hello-agent-request`** | Tag `google-adk`, `cookbook` và metadata `example: named-trace` |
| `cp1-trace-pipeline.png` | Trace tên **`research-pipeline`** | Span riêng cho `researcher` và `writer`, có số token |
| `cp1-trace-score.png` | Trace **`adk-request`** (id = mã `Scored trace_id`) | Tab **Scores** có `user-feedback = 1`, comment "The answer was helpful." |

Lưu ảnh vào `submission/evidence/`. Ghi **trace id** của cả 4 trace (nằm ở góc trên khi mở trace) để điền báo cáo.

---

## Bước 4 — Xóa kết quả offline cũ

Các file này đều do CLI sinh ra, nên xóa đi rồi sinh lại có trace là hợp lệ ("muốn làm lại thì chạy lại lệnh").

```bash
rm -f release/registry.json release/audit_log.jsonl release/bundles/v3-hotfix.yaml
rm -f submission/reports/*.json
mv release/bundles/v2.yaml ../v2.keep.yaml   # cất tạm v2 ra NGOÀI repo, để PR ở Bước 7 "thêm" nó vào
```

> Vì sao phải cất v2? PR ở Bước 7 phải **thêm** `v2.yaml` khi production vẫn là v1. Khi đó GitHub Actions mới so v2 với v1 và cho ra check xanh có ý nghĩa.

---

## Bước 5 — CP2 + CP3 có trace

> **Không thêm `--no-trace`** vào bất kỳ lệnh nào từ đây. Nếu output có dòng `(không gửi trace lên Langfuse)` thì trace đang **không** được gửi: quay lại Bước 2.

```bash
# --- CP2 ---
python src/run.py init                     | tee submission/evidence/cp2-init.txt
python src/run.py status
python src/run.py eval --label production  | tee submission/evidence/cp2-eval-v1.txt
```

Kết quả phải giống lần trước: `score 68.3% [cat 80.0%, pri 60.0%, esc 65.0%]`, digest `sha256:417e8368e80dc27a`.

**Thử sửa v1 rồi hoàn tác** (câu hỏi "Cần hiểu" của CP2):
```bash
sed -i 's/temperature: 0.2/temperature: 0.3/' release/bundles/v1.yaml
python src/run.py eval --label production 2>&1 | tee submission/evidence/cp2-tamper-v1.txt   # phải báo lỗi digest
git checkout -- release/bundles/v1.yaml     # HOÀN TÁC, bắt buộc
git status release/bundles/v1.yaml          # không được hiện "modified"
```

```bash
# --- CP3 ---
python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10.json
python src/run.py eval --bundle scratch/v1-temp.yaml --out submission/reports/eval-scratch-v1-temp.json

python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json \
  --candidate submission/reports/eval-v1-limit10.json --out submission/reports/gate-cp3-inconclusive.json \
  | tee submission/evidence/cp3-gate-inconclusive.txt          # → INCONCLUSIVE

python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json \
  --candidate submission/reports/eval-scratch-v1-temp.json --out submission/reports/gate-cp3-scratch.json \
  | tee submission/evidence/cp3-gate-scratch.txt               # → FAIL (score_drop 0.05)
```

### Lấy trace id và chụp ảnh CP2
In trace id của từng ticket trong report v1:
```bash
python -c "import json;r=json.load(open('submission/reports/eval-v1-417e8368.json',encoding='utf-8'));[print(i['ticket_id'],i['trace_id'],i['correct']) for i in r['items']]"
```
Ghi lại trace id của **T002** và **T005** (đây là 2 ticket có `'priority': False`).

Trên Langfuse:
1. **Tracing → Traces** → **Filter** → chọn cột **Version** = `v1-417e8368` → chụp `cp2-langfuse-filter-v1.png`.
2. Mở trace T002 (dán trace id vào ô tìm kiếm). Phần **input** là ticket, phần **output** của generation `triage` là `"priority": "P3"`, trong khi đáp án đúng là `P2` → chụp `cp2-trace-T002.png`. Làm tương tự với T005.

---

## Bước 6 — Commit lên `main` (production = v1)

```bash
git status            # KIỂM TRA: không có .env; không có release/bundles/v2.yaml
git add -A
git commit -m "CP0-CP3: digest, gate, release code + baseline v1 co trace"
git push
```

> Thư mục `notes/` cũng sẽ được commit. Nếu không muốn nộp ghi chú này, chạy `git rm -r --cached notes` trước khi commit và thêm `notes/` vào `.gitignore`.

---

## Bước 7 — PR thêm v2 → check XANH

**Trước tiên, bật GitHub Actions:** mở repo trên GitHub → tab **Actions**. Nếu GitHub hỏi thì bấm **"I understand my workflows, go ahead and enable them"**.

```bash
git checkout -b cp4-v2
mv ../v2.keep.yaml release/bundles/v2.yaml
python src/run.py ci --candidate release/bundles/v2.yaml | tee submission/evidence/cp4-ci-v2.txt   # thử trước: phải PASS
git add release/bundles/v2.yaml submission/evidence/cp4-ci-v2.txt
git commit -m "v2: them luat priority/escalate + vi du mau"
git push -u origin cp4-v2
```

Sau khi push, terminal in ra link dạng `https://github.com/Vietzanh/.../pull/new/cp4-v2`.
1. Mở link đó → **Create pull request**. Base là `main`, compare là `cp4-v2`.
2. Đợi khoảng 1–2 phút. Ở cuối trang PR, check **`eval-gate / gate`** sẽ chạy và chuyển thành ✅ xanh.
3. Bấm **Details** để xem log, thấy `GATE (gate-v1): PASS`.
4. Chụp trang PR có check xanh → `cp4-pr-green.png`. **Ghi lại link PR.**

**Nếu check đỏ:** bấm Details xem log.
- Lỗi ở bước *Test công khai*: có test fail. Chạy `pytest -q` ở máy để xem test nào.
- `Chưa có version production`: `release/registry.json` chưa được commit ở Bước 6.

---

## Bước 8 — Merge PR và phát hành v2

1. Trên trang PR, bấm **Merge pull request** → **Confirm merge**.
2. Ở máy:

```bash
git checkout main
git pull

python src/run.py release --candidate release/bundles/v2.yaml --judge-timeout 0.3 | tee submission/evidence/cp4-release-paused.txt
#   → PAUSED (judge_coverage 0.75 < 0.9), production vẫn v1
python src/run.py release --candidate release/bundles/v2.yaml | tee submission/evidence/cp4-release-promoted.txt
#   → PROMOTED, production v2
python src/run.py status
```

Ghi lại 2 **release id** (`rel-xxxxxxxxxx`) in ra trong log.

### So sánh trace v1 và v2 trên cùng ticket T002
Thay `<REL>` bằng release id của lần PROMOTED:
```bash
python -c "import json
for k in ('baseline','candidate'):
    r=json.load(open('submission/reports/<REL>-'+k+'.json',encoding='utf-8'))
    print(k, r['bundle']['version_label'], [ (i['trace_id'], i['output'][:60]) for i in r['items'] if i['ticket_id']=='T002'])"
```
Mở 2 trace đó trên Langfuse. v1 trả `"priority": "P3"` (sai), v2 trả `"priority": "P2"` (đúng). Chụp 2 trace đặt cạnh nhau → `cp4-trace-v1-vs-v2.png`.

```bash
git add -A
git commit -m "CP4: release v2 (paused, promoted)"
git push
```

---

## Bước 9 — PR hotfix → check ĐỎ (không merge)

```bash
python src/run.py make-fault | tee submission/evidence/cp5-make-fault.txt
#   → tạo release/bundles/v3-hotfix.yaml, "Tăng độ sáng tạo cho phần summary gửi khách"
git checkout -b cp5-hotfix
git add release/bundles/v3-hotfix.yaml
git commit -m "hotfix: tang do sang tao cho summary (cua dong nghiep)"
git push -u origin cp5-hotfix
```

1. Mở link PR → **Create pull request**.
2. Đợi check **`eval-gate / gate`** chuyển thành ❌ **đỏ**. Bấm Details thấy `GATE: FAIL`, `json_valid_rate 0.85`, `score_drop 0.2833`.
3. Chụp → `cp5-pr-red.png`. **Ghi link PR. KHÔNG merge.**

---

## Bước 10 — Xử lý sự cố trên `main`

```bash
git checkout main
git checkout cp5-hotfix -- release/bundles/v3-hotfix.yaml    # lấy file hotfix về main (cần commit để nộp)

python src/run.py diff --a release/bundles/v2.yaml --b release/bundles/v3-hotfix.yaml | tee submission/evidence/cp5-diff.txt
#   → params: temperature 0.2 → 1.3

python src/run.py release --candidate release/bundles/v3-hotfix.yaml | tee submission/evidence/cp5-release-blocked.txt
#   → BLOCKED

python src/run.py release --candidate release/bundles/v3-hotfix.yaml \
  --override emergency-promotion-v1 \
  --reason "Sales yeu cau len hotfix summary ngay trong toi, chap nhan rui ro va theo doi sat" \
  --ticket INC-2604 | tee submission/evidence/cp5-override.txt
#   → OVERRIDE-PROMOTED, production = v3

python src/run.py eval --label production | tee submission/evidence/cp5-observe-production.txt
#   → score 58.3%, json_valid 85%: thấy regression

time python src/run.py rollback --to-version 2 \
  --reason "v3-hotfix (temperature 1.3) lam hong JSON 15% va tut score 28 diem" \
  --ticket INC-2604 2>&1 | tee submission/evidence/cp5-rollback.txt
#   → production về v2; dòng "real" do lệnh time in ra là thời gian rollback

python src/run.py status | tee submission/evidence/cp5-status-final.txt
```

### Trace minh họa lỗi hotfix
Thay `<REL_BLOCKED>` bằng release id của lần BLOCKED:
```bash
python -c "import json;r=json.load(open('submission/reports/<REL_BLOCKED>-candidate.json',encoding='utf-8'));[print(i['ticket_id'],i['trace_id'],i['json_valid'],i['output'][:70]) for i in r['items'] if not i['json_valid'] or i['ticket_id']=='T014']"
```
Trên Langfuse, lọc **Version** = `cand-b60a38f9`:
- Trace **T002**: generation `triage` có mức **WARNING** "JSON không hợp lệ", output là `"priority": P3"` → chụp `cp5-trace-hotfix-1.png`.
- Trace **T024**: lỗi tương tự → chụp `cp5-trace-hotfix-2.png`.
- Trong panel trace có `model_parameters`, hiện `temperature: 1.3`. Nên để thông tin này lọt vào ảnh, vì nó nối trace về đúng trường bị đổi.

---

## Bước 11 — Bonus và commit cuối

```bash
python src/run.py drift | tee submission/evidence/b2-drift.txt                                   # PSI = 0.3464 → drift
python src/run.py eval --label production --dataset peak | tee submission/evidence/b2-eval-peak.txt
pytest -q                                                                                        # 13 passed
python src/run.py status
```

`status` phải hiện `production -> v2`, và 5 dòng audit gồm `paused`, `promoted`, `blocked`, `override-promoted`, `rolled-back`.

```bash
git status            # không có .env
git add -A
git commit -m "CP5 su co hotfix + bonus B1/B2 + evidence"
git push
```

Trên GitHub, có thể **Close** (không merge) PR hotfix.

---

## Bước 12 — Cập nhật báo cáo và nộp

Mở [report/individual/2A202604029_TranVietAnh.md](../report/individual/2A202604029_TranVietAnh.md) và:

1. **Xóa đoạn "Ghi chú trạng thái"** ở đầu, vì giờ đã có trace.
2. Điền **Email**.
3. Thay mọi `<TRACE_ID>` bằng trace id thật. Tìm nhanh bằng Ctrl+F `<TRACE_ID>`.
4. Thay `<link PR v2>` và `<link PR v3-hotfix>`.
5. **Release id đã đổi**: thay toàn bộ id cũ (`rel-21b32bb12f`, `rel-5fb122a192`, `rel-2d77a592b9`, `rel-2aeb036ae0`, `rel-50ac08a102`) bằng id mới. Lấy id mới từ `release/audit_log.jsonl` hoặc `python src/run.py status`.
6. Sửa **bảng Timeline** mục 6 theo giờ thật trong audit log (timestamp là UTC, cộng thêm 7 giờ ra GMT+7).
7. Sửa thời gian rollback theo dòng `real` của lệnh `time`.
8. Mục 8 "Khó khăn": thay câu "chưa có key..." bằng khó khăn thật bạn gặp, ví dụ lỗi 429 của Gemini hay cách tìm trace.
9. Mục 9 "Tự đánh giá": tự chấm điểm theo [RUBRIC.md](../RUBRIC.md).

**Chia sẻ trace cho coach:** mở từng trace được dẫn trong báo cáo → bấm **Share** → bật public → mở link bằng cửa sổ ẩn danh để kiểm tra. Có thể bỏ qua bước này nếu đã có ảnh chụp.

**Commit báo cáo và nộp:**
```bash
git add -A
git commit -m "Bao cao ca nhan Day26"
git push
```
Sau đó nộp link repo lên **LMS** trước 23:59.

---

## Checklist cuối (theo SUBMISSION.md)

- [ ] `pytest -q` pass toàn bộ
- [ ] `status`: production = v2; audit có đủ `paused`, `promoted`, `blocked`, `override-promoted`, `rolled-back`
- [ ] Đã commit `registry.json`, `audit_log.jsonl`, `submission/reports/*.json`, `v2.yaml`, `v3-hotfix.yaml`, `scratch/v1-temp.yaml`
- [ ] Không sửa tay file JSON nào; `v1.yaml` không bị đổi (`git diff release/bundles/v1.yaml` trống)
- [ ] Có ảnh: 4× `cp1-*`, `cp2-langfuse-filter-v1`, `cp4-pr-green`, `cp4-trace-v1-vs-v2`, `cp5-pr-red`, 2× `cp5-trace-hotfix-*`
- [ ] Báo cáo không còn `<TRACE_ID>` hay `<link ...>`; release id khớp audit log
- [ ] `git status` không có `.env`; ảnh không lộ key hay email
- [ ] Đã nộp link repo trên LMS
