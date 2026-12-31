# Trích xuất công việc từ biên bản họp

Mô hình đọc một biên bản họp tiếng Việt và trả về danh sách công việc được giao dưới dạng JSON: tên việc, người nhận, người duyệt, hạn, mức ưu tiên, loại công việc và câu trích làm căn cứ.

Mô hình nền là Qwen3-4B, fine-tune bằng QLoRA trên Kaggle, sau đó nén Q4_K_M để chạy trên CPU bằng llama.cpp.

## Kết quả

Bản nén Q4 sau khi tính hạn bằng code (`--recompute-due`):

| Chỉ số | Test (50 biên bản) | Validation (50) | Bộ khó (30) |
|---|---|---|---|
| F1 | 99,4% | 100% | 98,3% |
| Đúng người nhận | 98,4% | 98,5% | 97,6% |
| Đúng hạn | 97,6% | 99,2% | 95,3% |
| Đúng ưu tiên | 95,7% | 96,1% | 95,3% |
| Đúng loại công việc | 89,3% | 89,6% | 85,9% |

Trên Intel Core i5-1240P, RAM 16 GB, mỗi biên bản mất khoảng 52 giây (trung vị).

## Dữ liệu

| Tập | Số biên bản | Số công việc |
|---|---|---|
| `data/processed/train.jsonl` | 910 | 3.984 |
| `data/processed/val.jsonl` | 50 | 259 |
| `data/processed/test.jsonl` | 50 | 256 |
| `data/hard/new.jsonl` | 30 | 86 |

- Dữ liệu là biên bản tổng hợp, sinh bằng mô hình ngôn ngữ lớn theo [bộ hướng dẫn](prompts/generation_instructions.md), không phải biên bản họp thật.
- `data/raw/` chứa toàn bộ mẫu gốc kèm nhãn.
- `data/hard/hard.jsonl` gồm 30 mẫu khó và 10 biên bản dùng để tìm lỗi của bản trước.

## Cấu trúc thư mục

| Thư mục | Nội dung |
|---|---|
| `src/meeting_tasks/` | Schema, prompt, quy đổi ngày, kiểm tra nhãn, chấm điểm, gọi mô hình |
| `scripts/` | Các lệnh tạo kịch bản, build dữ liệu, train, đánh giá, xuất GGUF |
| `notebooks/` | Notebook train và xuất GGUF trên Kaggle |
| `prompts/` | Hướng dẫn sinh dữ liệu và gán nhãn |
| `tests/` | Test tự động |

## Cài đặt

Cần Python 3.10 trở lên. Các lệnh dưới đây dùng PowerShell.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest
```

Các thư viện train trong `requirements-train.txt` chỉ cần trên máy có GPU.

## Build dữ liệu

Giữ nguyên tập validation và test hiện có:

```powershell
python scripts/build_dataset.py --raw "data/raw/*.jsonl" --keep-val data/processed/val.jsonl --keep-test data/processed/test.jsonl
```

## Train

Chạy [kaggle_train_qlora.ipynb](notebooks/kaggle_train_qlora.ipynb) trên Kaggle với GPU T4, sau đó chạy [kaggle_export_gguf.ipynb](notebooks/kaggle_export_gguf.ipynb) để gộp adapter và nén. Notebook thứ hai so hai phiên bản mô hình nên cần adapter của cả hai.

Cấu hình: LoRA r=16, alpha=32, dropout 0,05, 2 epoch, learning rate 2e-4, batch hiệu dụng 16.

## Chạy và đánh giá mô hình

File mô hình không nằm trong repo vì dung lượng lớn (2,5 GB), cần đặt vào `outputs/models/`. Mở `llama-server` của [llama.cpp](https://github.com/ggml-org/llama.cpp):

```powershell
llama-server -m outputs/models/model-q4_k_m-pilot5.gguf -c 4096 -np 1 --port 8080
```

Mở cửa sổ khác để chấm điểm:

```powershell
python scripts/evaluate_model.py --eval-file data/processed/val.jsonl --server-url http://127.0.0.1:8080 --out-dir outputs/eval --recompute-due
```

Chấm lại từ câu trả lời đã lưu, không cần chạy mô hình:

```powershell
python scripts/score_predictions.py --eval-file data/processed/val.jsonl --predictions outputs/eval/predictions.jsonl --recompute-due
```

## Dùng trong ứng dụng

```python
from meeting_tasks.inference import chat_via_server
from meeting_tasks.postprocess import recompute_offset_due_dates
from meeting_tasks.prompt import build_prompt
from meeting_tasks.schema import Member, parse_output

meeting_date = "2026-11-20"
members = [Member(name="Trần Thị Mai", role="office_manager")]
transcript = "Bà Mai kiểm kê văn phòng phẩm, 3 tuần nữa báo cáo."

prompt = build_prompt(meeting_date, members, ["report", "support"], transcript)
result = chat_via_server("http://127.0.0.1:8080", prompt)
output = recompute_offset_due_dates(parse_output(result.text), meeting_date)
```

Cần thêm thư mục `src` vào `PYTHONPATH` trước khi chạy. Bước `recompute_offset_due_dates` tính lại các hạn như "3 tuần nữa" hoặc "trong 10 ngày" từ ngày họp.

## Hạn chế

- Chưa được đánh giá trên biên bản họp thật.
- Hạn theo thứ đôi khi lệch một tuần, hạn ngày/tháng rơi vào năm mới có thể sai năm.
- Việc không có cả người nhận lẫn hạn dễ bị bỏ sót.
- Nên để người dùng xem lại hạn và mức ưu tiên trước khi lưu.
