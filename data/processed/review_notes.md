# Ghi chú duyệt tay lô pilot 1–6 (120 mẫu, 587 task)

Phạm vi: đọc tay 35 mẫu khó (5 mẫu mỗi nhóm hard case) và chạy kiểm tra tự động trên toàn bộ 120 mẫu.

## Đúng, không cần sửa

- Ngày hạn khớp bộ giải ngày ở các mẫu đã kiểm, gồm họp cuối tuần, "tuần sau", "đầu tháng sau", "cuối tháng sau".
- Ca changed-mind lấy đúng người hoặc hạn cuối cùng, evidence trích đúng câu quyết định.
- Các bẫy (việc đã xong, đề xuất chưa duyệt, việc bị hủy) không bị gán thành task.
- Ca no-assignee và assignee-not-in-list cho assignee null (chưa phân công, TBD, người của agency, DevOps, kiểm toán).
- 34 task có họ tên người nhận không nằm trong evidence (evidence chỉ ghi "Bà", "Nhận"). Tên suy ra được từ ngữ cảnh, chấp nhận.

## Vấn đề hệ thống

1. priority lệch: MEDIUM 549/587, HIGH 26, URGENT 12, LOW 0.
2. start_date rỗng 587/587, estimated_minutes chỉ có 1 task.
3. reviewers gần như luôn rỗng (6 người trong toàn bộ).
4. assignee null chỉ 10/587.
5. task_type nhiễu: NDA bị gán design, viết bài PR là feature, review hợp đồng lúc research lúc support; 87 task null. sc-1-00039 từng bị ép "design" thành "feature".
6. Văn bản đơn điệu: bản dài trung bình 461 từ, mẫu câu "Bà X nhận ... hạn thứ Y" lặp lại nhiều, hạn chủ yếu là các cụm quen thuộc.
7. Cùng một tác giả viết transcript và nhãn nên việc duyệt không độc lập, có thể học theo văn phong của người sinh.

## Đã chỉnh

`prompts/generation_instructions.md` có thêm mục "Phân bố bắt buộc từ lô 7" (priority, start_date, estimated_minutes, reviewers, assignee null, task_type null, văn phong đa dạng).
Lô 1–6 đã được gắn lại nhãn sau khi lô 7–9 hoàn thành, theo cách: thêm cụm dấu hiệu vào đúng câu giao việc trong biên bản rồi cập nhật `evidence` và nhãn tương ứng (không đổi nhãn khi biên bản không có căn cứ).
- priority: 106 task thành LOW (", không gấp", ", làm khi có thời gian"...), 34 task thành HIGH (", việc ưu tiên cao"...).
- estimated_minutes: 50 task (", ước tính khoảng 2 tiếng"...).
- start_date: 22 task (", bắt đầu từ thứ Hai", tính theo ngày họp).
- reviewers: 44 task (", bà Yến duyệt"...), chỉ khi tên người duyệt xuất hiện trong biên bản kèm cách xưng hô.
- task_type: 88 task chuyển về null vì tiêu đề không khớp loại (ví dụ "Rà soát hợp đồng" gắn report).
Chưa gắn reviewers cho các câu đã có sẵn "gửi bà Yến duyệt" trong lô 1–6.

## Kết quả lô 7–9 (60 mẫu, 251 task) sau khi chỉnh

Chạy `build_dataset.py` trên toàn bộ 180 mẫu: 0 bị loại, 0 trùng.

| Chỉ số | Lô 1–6 | Lô 7–9 |
|---|---|---|
| LOW / HIGH / URGENT | 0 / 4% / 2% | 24% / 20% / 7% |
| start_date | 0% | 9% |
| estimated_minutes | 0,2% | 12% |
| reviewers | 1% | 13% |
| assignee null | 2% | 11% |
| task_type null | 15% | 18% |

Còn lệch so với mục tiêu: HIGH hơi cao (mục tiêu 10–15%), start_date hơi thấp (mục tiêu 15%). Bản dài trung bình 378 từ, vẫn ngắn hơn đặc tả (1500–2500 token). Văn phong vẫn do một tác giả viết nên cần kiểm tra lại trên văn bản thật khi có.

## Tổng kết sau lô 10–12 (240 mẫu, 1.087 task)

Chạy `build_dataset.py` trên 240 mẫu: 0 bị loại, 0 trùng.

| Chỉ số (% task) | Lô 1–6 (đã gắn lại) | Lô 7–9 | Lô 10–12 | Tất cả |
|---|---|---|---|---|
| LOW | 18 | 24 | 22 | 20 |
| MEDIUM | 70 | 49 | 51 | 61 |
| HIGH | 10 | 20 | 21 | 15 |
| URGENT | 2 | 7 | 6 | 4 |
| start_date | 4 | 9 | 12 | 7 |
| estimated_minutes | 9 | 12 | 14 | 11 |
| reviewers | 9 | 13 | 12 | 10 |
| assignee null | 2 | 11 | 5 | 5 |
| task_type null | 30 | 18 | 27 | 26 |

Lỗi còn lại: assignee null ở lô 10–12 chỉ 5% (mục tiêu 10%), start_date toàn bộ 7% (mục tiêu 15%). Nên tăng ca không có người nhận ở các lô sau.

## Tổng kết sau lô 13–15 (300 mẫu, 1.368 task)

Chạy `build_dataset.py` trên 300 mẫu: 0 bị loại, 0 trùng, 39 cuộc họp không có task. Trong lô 13 có 2 mẫu bị validator loại lúc viết đầu (bằng chứng không nằm trong văn bản, loại task_type ngoài danh sách), đã sửa trước khi chốt.

| Chỉ số (% task) | Lô 10–12 | Lô 13–15 | Tất cả |
|---|---|---|---|
| LOW | 22 | 16 | 19 |
| MEDIUM | 51 | 59 | 61 |
| HIGH | 21 | 15 | 15 |
| URGENT | 6 | 9 | 5 |
| start_date | 12 | 29 | 12 |
| estimated_minutes | 14 | 13 | 11 |
| reviewers | 12 | 5 | 9 |
| assignee null | 5 | 28 | 9 |
| task_type null | 27 | 20 | 25 |

Điều chỉnh theo yêu cầu: assignee null và start_date được tăng mạnh ở lô 13–15 (28% và 29%, mục tiêu đặt ra là ≥12% và ≥18%). Cả hai đã vượt mục tiêu khá xa, nên các lô sau hạ về khoảng 12–15% null và 15–18% start_date để mô hình không học thói quen trả null.

Điểm cần cân lại ở các lô sau:
- reviewers chỉ 5% ở lô 13–15 (mục tiêu 10%).
- URGENT lên 9% ở lô 13–15 (tổng 5%), vẫn chỉ gắn khi có từ khóa gấp/khẩn/hôm nay/trong ngày.
- LOW 16% ở lô 13–15, thấp hơn mục tiêu 20%.
- Nhiều mẫu dùng bảng phân công "Chưa phân công" và dòng "chưa ai nhận", văn phong null còn lặp mẫu; nên thêm cách nói khác (ví dụ "cần người hỗ trợ", "để sau").
- Vẫn do một tác giả viết cả văn bản lẫn nhãn nên cần kiểm tra lại trên văn bản thật.

## Tổng kết sau lô 16–18 (360 mẫu, 1.700 task)

Chạy `build_dataset.py` trên 360 mẫu: 0 bị loại, 0 trùng, 45 cuộc họp không có task. Trong lúc viết, validator bắt 1 lỗi gõ sai bằng chứng (lô 16) và 1 task thiếu so với kịch bản (lô 17), đã sửa trước khi chốt.

| Chỉ số (% task) | Lô 13–15 | Lô 16–18 | Tất cả |
|---|---|---|---|
| LOW | 16 | 15 | 19 |
| MEDIUM | 59 | 69 | 62 |
| HIGH | 15 | 13 | 15 |
| URGENT | 9 | 3 | 5 |
| start_date | 29 | 19 | 13 |
| estimated_minutes | 13 | 14 | 12 |
| reviewers | 5 | 12 | 10 |
| assignee null | 28 | 17 | 11 |
| task_type null | 20 | 15 | 23 |

Đã cân lại so với lô 13–15: reviewers về 12%, URGENT về 3%, start_date 19% (mục tiêu 15–18%), HIGH 13%.

Còn lệch:
- assignee null 17% (mục tiêu 12–15%) do nhiều kịch bản có cờ no-assignee, và LOW chỉ 15% (mục tiêu 20%).
- Cách nói "chưa phân công / chưa ai nhận / owner TBD" vẫn lặp. Đã thêm vài cách khác ("ai rảnh nhận giúp", "để công ty tư vấn lo", "tạm để ngỏ", "looking for a volunteer") nhưng chưa đủ đa dạng.
- Một số task không có hạn do deadline mơ hồ ("khi nào có thời gian", "sớm nhất có thể") được gắn due_date null, đây là cố ý ở hai kịch bản vague-deadline.
- Vẫn một tác giả viết cả văn bản lẫn nhãn.

## Tổng kết sau lô 19–24 (480 mẫu, 2.278 task)

Chạy `build_dataset.py` trên 480 mẫu: 0 bị loại, 0 trùng, 59 cuộc họp không có task. Cả 12 file của lô 19–24 qua `chk.py` ngay lần chạy đầu, không phải sửa lỗi nào. Lô 19–24 gồm 120 mẫu và 578 task, thêm train 460 và eval 20.

| Chỉ số (% task) | Lô 16–18 | Lô 19–24 | Tất cả |
|---|---|---|---|
| LOW | 15 | 16 | 18 |
| MEDIUM | 69 | 65 | 63 |
| HIGH | 13 | 15 | 15 |
| URGENT | 3 | 5 | 5 |
| start_date | 19 | 17 | 14 |
| estimated_minutes | 14 | 14 | 12 |
| reviewers | 12 | 12 | 10 |
| assignee null | 17 | 13 | 11 |
| task_type null | 15 | 21 | 22 |

Đã cân lại so với lô 16–18: assignee null về 13% (trong khoảng 12–15%), start_date 17%, URGENT 5% (chỉ gắn khi có từ gấp/khẩn/hôm nay/trong ngày), HIGH 15%, reviewers 12%.

Cách nói null đã đa dạng hơn: "ai rảnh nhận giúp", "tạm để ngỏ", "đang tìm người", "chưa chốt người phụ trách", "owner TBD", "nobody has volunteered", "nobody has picked it up", và người ngoài danh sách (bên đối tác, nhà cung cấp phần mềm, công ty kiểm định) được gán assignee null.

Còn lệch:
- LOW 16% ở lô này (tổng 18%), vẫn dưới mục tiêu 20%.
- Tổng start_date chỉ 14% vì các lô 1–12 còn thấp; riêng lô 13–24 đạt khoảng 19%.
- Văn bản mẫu vẫn lặp cấu trúc "Người + việc + thứ + ghi chú", và các cụm "ưu tiên cao / không gấp / khoảng N tiếng" xuất hiện nhiều lần. Mô hình có thể học cú pháp này thay vì hiểu ngữ cảnh.
- Hard case chỉ mang tính biểu diễn: `typos-mixed-english` mới chỉ chen vài từ tiếng Anh và một lỗi chính tả nhỏ, chưa giống văn bản ghi chú thật.
- Vẫn một tác giả viết cả văn bản lẫn nhãn, nên cần kiểm tra lại trên biên bản thật trước khi tin vào số liệu đánh giá.

## Tổng kết sau lô 25 (500 mẫu, 2.397 task)

Chạy `build_dataset.py` trên 500 mẫu: 0 bị loại, 0 trùng, 59 cuộc họp không có task, train 480 và eval 20. Cả hai file lô 25 qua `chk.py` ngay lần đầu.

Lô 25 (20 mẫu, 119 task) có LOW 22%, MEDIUM 62%, HIGH 13%, URGENT 3%, start_date 14%, estimated_minutes 15%, reviewers 13%, assignee null 7%, task_type null 3%. Tính cả 500 mẫu: LOW 18%, HIGH 15%, URGENT 5%, start_date 14%, assignee null 11%, task_type null 22%.

Còn lệch:
- Lô 25 tăng LOW nhưng assignee null chỉ 7% và task_type null 3%, thấp hơn các lô trước vì kịch bản lô này ít cờ no-assignee và ít danh sách task_type rỗng.
- start_date 14% vẫn dưới mục tiêu 15–18%.
- Các hạn chế về văn phong lặp và một tác giả viết cả văn bản lẫn nhãn ở các mục trước vẫn còn nguyên.
