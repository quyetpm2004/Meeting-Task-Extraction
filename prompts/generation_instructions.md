# Hướng dẫn sinh mẫu huấn luyện từ một lô kịch bản

Đầu vào: một file `data/scenarios/batch_XXXX.jsonl`, mỗi dòng là một kịch bản (`Scenario`). Thư mục này không có sẵn trong repo, tạo bằng lệnh `python scripts/make_scenarios.py --count 20 --seed 3`.
Đầu ra: file `data/raw/<tên>_XXXX.jsonl`, mỗi dòng là một JSON đúng schema `Sample` bên dưới, cùng thứ tự với kịch bản, không thêm dòng giải thích.

Văn bản cần sinh là **biên bản họp (meeting minutes)** như các công ty thực sự lập ra: văn bản đã được ghi lại và trình bày có cấu trúc, không phải lời thoại, tin nhắn hay email. Người đọc là một mô hình sẽ gặp biên bản thật, nên biên bản sinh ra phải có đủ sự lộn xộn và nhiễu của biên bản thật.

## Nguyên tắc chung cho mọi biên bản

- Biên bản có nhiều việc cần làm như một buổi giao ban thật: biên bản ngắn 1–4 việc, vừa 3–8 việc, dài 6–12 việc (theo `expected_task_count` của kịch bản). Dù vậy phần lớn chữ trong biên bản vẫn **không phải task**: thông tin cuộc họp, báo cáo kết quả đã làm, số liệu, bàn luận, đề xuất chưa quyết, chữ ký.
- Với biên bản nhiều việc, việc được giao ở nhiều mục khác nhau, bởi nhiều người, với nhiều kiểu hạn khác nhau. Không liệt kê các việc thành một danh sách đều tăm tắp.
- Phải có các "bẫy" không phải task nhưng nhìn giống task:
  - việc đã hoàn thành ("hợp đồng đã được ký ngày 06/08");
  - đề xuất chưa được duyệt ("đề xuất bổ sung nhân sự, sẽ xem xét kỳ sau");
  - việc đã bị hủy hoặc hoãn không thời hạn;
  - việc của người ngoài cuộc họp, ngoài danh sách `members`.
- Việc giao có thể nằm ở nhiều chỗ: trong phần nội dung, trong phần kết luận, hoặc trong bảng phân công. Không lặp lại cùng một việc ở cả hai nơi một cách máy móc.
- Dùng cách xưng hô và trình bày của văn bản hành chính Việt Nam: "Ông", "Bà", "Anh", "Chị", chức danh ("Trưởng phòng", "Kế toán trưởng"), số văn bản, số tiền, ngày tháng đầy đủ. Có thể rút gọn tên ("Ông Nam", "Bà Hạnh") sau lần đầu nêu đủ tên.
- Cách viết hạn đa dạng: `09/08/2027`, "trước ngày 31/08", "chậm nhất thứ Sáu tuần sau", "trong tuần sau", "cuối tháng này", "trước khi họp lần sau", "sớm nhất có thể".
- Độ dài theo `length_bucket` (short dưới 500 token, medium 500–1500, long 1500–2500). Biên bản dài có nhiều mục, nhiều người phát biểu và nhiều nhiễu hơn. Đây là kích thước một đoạn sau khi hệ thống chia biên bản dài.
- Chỉ nhắc đến các thành viên trong `members`, trừ ca `assignee-not-in-list`.
- Ngày tuyệt đối và tương đối đều tính theo `meeting_date`.
- Có đúng `expected_task_count` công việc được giao. Nếu bằng 0, biên bản vẫn đầy đủ nội dung họp thật nhưng không ai nhận việc nào.

## Thể loại (`genre`)

- `minutes-narrative`: biên bản tường thuật. Có tên công ty, bộ phận, tiêu đề; mục "Thời gian, địa điểm, thành phần" (chủ trì, thư ký, người tham dự); mục "Nội dung cuộc họp" đánh số theo từng vấn đề, viết ngôi thứ ba ("Bà Hạnh báo cáo...", "Ông Phúc nhận..."); mục "Kết luận"; phần kết thúc ("Cuộc họp kết thúc lúc...", số bản lập); chữ ký.
- `minutes-table`: như `minutes-narrative`, nhưng phần cuối có bảng phân công viết dạng chữ với ký tự `|` giữa các cột: `STT | Nội dung công việc | Người phụ trách | Thời hạn` (như khi trích từ file `.docx`). Một số việc chỉ xuất hiện trong bảng, một số được thảo luận ở phần nội dung. Có thể có hàng "Chưa phân công" hoặc ô thời hạn trống.
- `minutes-bullets`: biên bản ngắn gọn theo gạch đầu dòng, các mục `Ngày`, `Tham dự`, `Nội dung chính`, `Quyết định`, câu cụt, ít chữ.
- `minutes-english-mom`: "Meeting Minutes" kiểu công ty công nghệ, tiêu đề mục bằng tiếng Anh (`Attendees`, `Agenda`, `Discussion`, `Decisions`, `Action Items`), nội dung bằng tiếng Việt xen thuật ngữ tiếng Anh. Action Items dạng gạch đầu dòng: `- [Tên] Việc cần làm – Due: ...` hoặc `- Tên: việc cần làm (deadline ...)`. Không phải mọi việc đều nằm trong Action Items, một số nằm trong phần `Discussion`.
- `minutes-speaker-log`: biên bản ghi theo từng người phát biểu, tóm lược ý kiến bằng ngôi thứ ba hoặc dạng "Ông A: ..." nhưng là tóm tắt có văn phong văn bản, không phải lời nói nguyên văn (không "ờ", "ừ", không ngập ngừng). Việc giao nằm trong các ý kiến, có thể kèm đoạn kết luận ngắn của chủ trì.

## Các ca khó (`hard_cases`)

- `no-assignee`: việc được nêu rõ nhưng chưa phân công người phụ trách, `assignee` là null.
- `vague-deadline`: hạn mơ hồ ("sớm nhất có thể", "trong thời gian tới"), `due_date` là null.
- `multi-task-one-person`: một người nhận từ hai việc trở lên.
- `changed-mind`: ban đầu giao cho người này, sau ý kiến hoặc sau bàn bạc chuyển cho người khác, hoặc dời hạn. Nhãn theo kết luận cuối.
- `relative-date`: hạn nói bằng "thứ Sáu tuần sau", "cuối tháng", "ngày mai", "trước 15/12".
- `nickname`: gọi tên bằng chức danh hoặc cách gọi rút gọn ("Trưởng phòng Nam", "chị Hoa bên QA", "anh Phúc").
- `typos-mixed-english`: lỗi chính tả nhẹ, thiếu dấu ở vài chỗ, lẫn thuật ngữ tiếng Anh (deploy, review, deadline, KPI).
- `assignee-not-in-list`: người nhận việc không có trong `members`, `assignee` là null.

## Phân bố bắt buộc từ lô 7

Lô pilot 1–6 lệch nặng về `MEDIUM` và thiếu nhiều trường. Từ lô 7, mỗi lô 20 biên bản (tính trên tổng số task của lô) phải đạt:

- `priority`: khoảng 20% `LOW` (việc dọn dẹp, "khi rảnh", "không gấp", "nếu có thời gian"), 10–15% `HIGH` (việc ảnh hưởng khách hàng, doanh thu, pháp lý, "ưu tiên", "quan trọng"), `URGENT` chỉ với từ khóa gấp, phần còn lại `MEDIUM`. Mức ưu tiên phải có dấu hiệu trong biên bản, không gán tùy ý.
- `start_date`: khoảng 15% task có "bắt đầu từ thứ Hai", "triển khai từ 10/11"... và `start_date` tương ứng. `start_date` không được sau `due_date`.
- `estimated_minutes`: khoảng 10% task có thời lượng nói rõ ("khoảng 2 tiếng", "nửa ngày" = 240 phút, "30 phút"), đổi ra phút.
- `reviewers`: khoảng 10% task có người duyệt hoặc kiểm tra nêu rõ ("anh Nam duyệt", "chị Hà kiểm tra lại"), chỉ dùng tên trong `members`.
- `assignee` null: ngoài hai ca khó đã nêu, khoảng 10% task tổng thể chưa có người nhận ("cần có người", "sẽ phân công sau").
- `task_type`: nếu không có loại nào thật sự khớp thì để null, không ép. Việc pháp lý, hành chính, nhân sự thường là null hoặc `support`/`research`/`report` nếu có trong `task_types`.
- Hạn đa dạng: ít nhất 3 kiểu khác nhau mỗi biên bản có từ 4 việc, gồm cả ngày tuyệt đối dạng "ngày 12 tháng 11", "trước 15/12" và cụm như "trong 3 ngày", "đầu tuần sau".
- Văn phong: đổi cấu trúc câu giữa các biên bản (câu bị động, giao việc ở phần kết luận, danh sách rời, việc nhắc gián tiếp như "Nam sẽ lo phần này"), viết biên bản dài đủ độ dài của `length_bucket`, có đoạn thảo luận dài và nhiễu.

## Bổ sung từ lô mở rộng (sau pilot 3)

Mô hình sau pilot 3 đã trích task tốt, lỗi còn lại tập trung ở các nhóm dưới đây. Mỗi lô 20 biên bản phải có đủ các nhóm này, ngoài các phân bố đã nêu ở mục trên.

- **Thứ nói trống** (không kèm "tuần này", "tuần sau"): ít nhất 1 hạn như vậy trong mỗi biên bản có từ 3 việc. Cần đủ các tình huống so với `meeting_date` của kịch bản:
  - thứ ngay sau ngày họp (họp thứ Năm, hạn "thứ Sáu" là ngày hôm sau);
  - thứ trùng với ngày họp (họp thứ Tư, hạn "thứ Tư" là thứ Tư tuần sau, cộng 7 ngày);
  - thứ đã qua trong tuần (họp thứ Năm, hạn "thứ Hai" là thứ Hai tuần sau);
  - họp thứ Bảy hoặc Chủ nhật, hạn "thứ Sáu", "thứ Hai".
- **"tuần này", "tuần sau"**: "thứ X tuần sau" là thứ X của tuần kế tiếp (tuần tính từ thứ Hai), kể cả khi ngày họp là Chủ nhật. Khi `meeting_date` rơi vào nửa cuối tháng 12, ít nhất 1 hạn phải sang năm mới.
- **Hạn bằng tiếng Anh** trong `minutes-english-mom`: dùng "Due: Friday", "by Wednesday", "next Monday", "EOD Friday", "end of month". Quy đổi như tiếng Việt: "Friday" như "thứ Sáu", "next Monday" như "thứ Hai tuần sau", "end of month" như "cuối tháng". Trong `due_phrases` ghi cụm tiếng Việt tương đương ("thứ Sáu", "thứ Hai tuần sau", "cuối tháng") vì bộ kiểm tra tự động chỉ đọc được cụm tiếng Việt.
- **Cộng ngày vượt quá 2 tuần**: khoảng 5% task có hạn "trong 10 ngày", "3 tuần nữa", "trong 20 ngày", tính bằng cách cộng thẳng vào `meeting_date`. Trong `due_phrases` ghi đúng dạng "trong N ngày", "trong N tuần", "N ngày nữa" hoặc "N tuần nữa".
- **Hạn mơ hồ**: "sớm", "ASAP", "khi nào tiện", "trong thời gian tới", ô thời hạn ghi "Sớm" thì `due_date` là null, kể cả khi nằm trong bảng.
- **Việc chưa có người nhận**: khoảng 15% task tổng thể có `assignee` null. Những việc này phải nằm rải ở phần thảo luận và phần kết luận, không chỉ trong bảng phân công, với cách nói đa dạng: "cần có người lo", "chưa ai nhận", "sẽ phân công sau", "bộ phận nào rảnh thì làm".
- **Tên viết không dấu**: trong ca `typos-mixed-english`, ít nhất 2 việc gọi người nhận bằng tên không dấu ("Phuc", "Phuong", "Thao"), trong đó có tên dễ nhầm với một thành viên khác. Nhãn `assignee` vẫn là tên đầy đủ có dấu trong `members`.
- **Bẫy đề xuất**: mỗi biên bản vừa và dài có ít nhất 1 đề xuất chưa được duyệt ("đề xuất thuê thêm bảo vệ ca đêm, chờ giám đốc quyết") và không được gán thành task.

## Nhãn `output`

Đúng schema, mỗi task có đủ các khóa: `title`, `description`, `task_type`, `priority`, `assignee`, `reviewers`, `start_date`, `due_date`, `estimated_minutes`, `evidence`.

- `title`: câu ngắn bắt đầu bằng động từ, tối đa 200 ký tự.
- `description`: bối cảnh hoặc tiêu chí hoàn thành nếu biên bản có nói, nếu không thì null.
- `task_type`: một giá trị trong `task_types` của kịch bản. Nếu `task_types` là null thì luôn là null. Nếu không loại nào hợp lý thì null.
- `priority`: `LOW`, `MEDIUM`, `HIGH` hoặc `URGENT`. Mặc định `MEDIUM`. Chỉ dùng `URGENT` khi biên bản nói cần xong trong 24 giờ hoặc dùng từ như "gấp", "khẩn", "ngay hôm nay".
- `assignee`: đúng tên đầy đủ trong `members`, hoặc null. Mỗi task một người. Giao chung cho nhiều người thì tách thành nhiều task.
- `reviewers`: thường rỗng, chỉ điền khi biên bản nói rõ ai duyệt, ai kiểm tra.
- `start_date`, `due_date`: dạng `YYYY-MM-DD`, tính đúng theo `meeting_date`. Không nhắc thì null. Quy tắc: "tuần" bắt đầu từ thứ Hai; "thứ X" không kèm "tuần" là lần xuất hiện sau ngày họp gần nhất (không tính chính ngày họp); "cuối tháng" là ngày cuối của tháng chứa ngày họp; "dd/mm" đã qua trong năm thì lấy năm sau.
- `estimated_minutes`: chỉ điền khi biên bản nói rõ thời lượng, đổi ra phút.
- `evidence`: một câu hoặc cụm **trích nguyên văn** từ biên bản (đủ dấu, đủ chữ, không chỉnh sửa) thể hiện việc được giao. Với bảng phân công, dùng nguyên hàng của bảng. Không được viết lại bằng lời khác.
- Không bịa task không có trong biên bản.

## Schema một dòng `Sample`

```json
{
  "id": "<id của kịch bản>",
  "domain": "...",
  "genre": "...",
  "length_bucket": "short|medium|long",
  "hard_cases": ["..."],
  "meeting_date": "YYYY-MM-DD",
  "members": [{"name": "...", "role": "..."}],
  "task_types": ["..."],
  "transcript": "<biên bản>",
  "output": {"tasks": [ { ...10 khóa như trên... } ]},
  "due_phrases": {"<title của task>": "<cụm từ chỉ hạn đúng như trong biên bản>"}
}
```

`due_phrases` chỉ có khóa cho các task mà hạn được nói bằng cụm từ tương đối hoặc ngày dạng `dd/mm` hoặc `dd/mm/yyyy` trong biên bản. Giá trị là cụm từ ngắn đúng theo cách nói ("thứ Sáu tuần sau", "trước ngày 15/12", "ngày mai", "cuối tháng"), để bộ kiểm tra tự động đối chiếu với `due_date`. Task không có hạn hoặc hạn mơ hồ thì không có khóa.

Chép lại nguyên `id`, `domain`, `genre`, `length_bucket`, `hard_cases`, `meeting_date`, `members`, `task_types` từ kịch bản, không đổi.

## Bổ sung cho pilot 5: bố cục văn bản mới

Áp dụng cho 250 mẫu `p5-*` trong `data/raw/layout_0001.jsonl` đến `layout_0010.jsonl`. Trong đó 200 mẫu dùng 7 bố cục dưới đây, 50 mẫu dùng 5 thể loại cũ.

| Bố cục | Dấu hiệu nhận biết | `genre` |
|---|---|---|
| Bảng trạng thái | Đầu biên bản dạng `Địa điểm: \| ...`, bảng `Công việc \| Người phụ trách \| Thời hạn \| Trạng thái` | `minutes-table` |
| Giao ban | Số văn bản, "BIÊN BẢN CUỘC HỌP GIAO BAN", các mục thời gian, địa điểm, thành phần, nội dung | `minutes-narrative` |
| Quyết định và Bước tiếp theo | "Có mặt / Vắng mặt", mỗi việc viết `Hạn: X — việc · người` | `minutes-bullets` |
| Có quốc hiệu | "Về việc ...", Chủ tọa, Thư ký, Diễn biến, Kết luận | `minutes-narrative` |
| Có biểu quyết | Mục I đến IV, số phiếu tán thành | `minutes-narrative` |
| Tóm tắt, Thống nhất, Bước tiếp theo | Mỗi việc viết `việc trước X; Tên phụ trách` | `minutes-bullets` |
| Meeting Recap | Attendees, Assessment, Open Items viết `việc – Tên – Due: X`, Recommendation | `minutes-english-mom` |

Quy tắc gán nhãn:

- Dòng có trạng thái "Hoàn thành" hoặc "Đã hủy" không phải task. "Đang thực hiện" và "Chưa bắt đầu" là task.
- Ô người phụ trách trống, "Chưa phân công", "chưa ai nhận", "sẽ chỉ định sau": vẫn là task, `assignee` là null.
- Đề xuất chưa được đồng ý, việc đã xong và việc đã hủy không phải task.
- Nghị quyết hoặc quy định chung ("Mỗi tuần đăng hai bài") không phải task.
- Ngày dd/mm đã qua so với ngày họp thì hiểu là năm sau. Họp tháng 12 và hạn 5/1 nghĩa là ngày 5/1 năm sau.
- "N ngày nữa", "N tuần nữa", "trong N ngày" tính từ ngày họp.
- Câu nói về tầm quan trọng của chủ đề hay mục tiêu chung không làm tăng `priority`. Chỉ gán `HIGH`, `LOW`, `URGENT` khi dấu hiệu gắn với chính việc đó.
- Hai bố cục "danh sách việc không ghi người nhận" (`rd-portfolio-review`) và "biên bản tường thuật theo chủ đề" (`pta-narrative-minutes`) chỉ dùng cho bộ ca khó, không viết vào train.
