# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | Mode `mock` (LLM_MODE=mock, 0 USD, 0 lượt gọi mạng), model mock theo mặc định của repo; Python 3.12.16, uv 0.13.13. |
| Lý do chọn ngưỡng trước val | Chọn chỉ từ trace dev (`results/failure_clusters.json`: v0 dev 9/20, ba cụm mỗi cụm 3 bài trượt: chunk:edge_empty, dedupe:edge_order, moving_average:edge_window), chốt và khóa trước khi có ứng viên. Một ứng viên chỉ nhắm một cụm nên mức tăng hợp lý là vài bài trên 40 cặp val: `min_net_gain` 4 (+10 pp, mỗi cặp đổi là 2,5 pp nên 4 cặp vượt nhiễu một hai bài); `max_broken` 2 vì tăng ròng có thể che việc phá bài đã đạt; `max_protected_broken` 0 và `max_critical` 0 cố định; `max_token_increase_pct` 15 (thấp hơn ngưỡng mẫu 20) vì chỉ thêm 1–3 câu lesson ngắn, ước tính chỉ tăng vài phần trăm token, nên tăng trên 15% là dấu hiệu nhồi ngữ cảnh; `require_significance` false với alpha 0,10 vì 40 cặp có công suất thấp, vẫn báo p và CI nhưng không dùng p để chặn. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không dùng ứng viên mẫu (`used_example: false`), không sửa tay (`edited_by_human: false`). Ứng viên v1 do `starter/propose.py` đóng gói từ `submission/idea.json`: một câu lesson tiếng Anh nối vào cuối `system_prompt.md`, nhắm cụm `chunk:edge_empty`, dựa trên issue.md của ba bài dev `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf` (yêu cầu từ chối input rỗng và size không dương, giữ batch cuối). Dự đoán trước khi đo: +7,5 pp (khoảng 3 bài ròng trên 40 cặp) và +6 % token. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | a1dab2db353f208dfe50c16bae5ad0ef2ea339fffcbdd277e04714b6163e19ca |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 7.5 pp |
| Dự đoán Δtoken | 6 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 16 / 9 / 4 / 11 |
| Hồi quy protected | 0 |
| Δpass | 12,50 pp |
| McNemar exact p | 0,2668 |
| Khoảng tin cậy 90 % | -2,50 đến 27,50 pp |
| Δtoken | 6,23 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | v1 chỉ thêm một dòng vào cuối `system_prompt.md`: “Raise ValueError for empty input and for a nonpositive batch size before slicing. Keep the final partial batch.” Cả hai vế lấy từ issue.md và source của ba bài dev `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf` (cụm `chunk:edge_empty`): issue ghi “keep the final partial batch. Reject empty input and nonpositive size”, còn code v0 dùng `range(0, len(items)-size+1, size)` nên rơi batch cuối và không kiểm tra input. Trace dev cho thấy cả ba bài qua test công khai nhưng trượt tag `edge_empty` của evaluator. Lesson do Claude soạn nháp từ các bằng chứng này, người nộp rà lại. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | REJECT (mã thoát 1, `results/gate_report.json`). Vi phạm duy nhất: c = 4 vượt `max_broken` = 2. Các ngưỡng còn lại đều đạt: tăng ròng b − c = 5 ≥ `min_net_gain` 4; c_protected = 0 ≤ 0; critical = 0 ≤ 0; Δtoken 6,23 % ≤ `max_token_increase_pct` 15 %. `require_significance` là false nên p = 0,2668 không dùng để chặn, nhưng CI 90 % [−2,5; 27,5] pp chứa 0. |
| Δpass và Δtoken: dự đoán so với đo thật | Dự đoán (khóa trước val): Δpass +7,5 pp, Δtoken +6 %. Đo thật: Δpass +12,5 pp (v0 20/40 → v1 25/40, b = 9, c = 4) và Δtoken +6,23 % (466,55 → 495,60 token mỗi tác vụ). Δtoken dự đoán đúng; Δpass thấp hơn thực tế 5 pp. Phần lớn mức tăng nằm đúng chỗ đã nhắm: 4 bài `chunk` cùng chuyển từ trượt sang đạt (nhóm này 0/5 → 4/5), còn 9 lượt đổi ở các nhóm khác chỉ tạo ròng +1, nên dự đoán 3 bài ròng đúng về hướng nhưng đo ra nhiều hơn. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | 13 bài đổi kết quả (nguồn `flips` trong `results/gate_report.json`). Cải thiện b = 9: bốn bài `chunk` (`val-chunk-0cb759c88b`, `val-chunk-3877a78313`, `val-chunk-89d0ae5397` là bài protected, `val-chunk-aca6163b3d`, tag `edge_empty`, đúng cụm nhắm) và năm bài ngoài cụm: `val-merge-config-ab1d9cd77f` (`edge_none`), `val-normalize-name-9e8f1ddaab` (`edge_unicode`), `val-paginate-2f5a39369a` (`edge_bounds`), `val-parse-ts-8ddd7cdd5c` (`edge_tz`), `val-round-money-a9c0827bec` (`edge_rounding`). Bị làm hỏng c = 4, không bài nào protected: `val-merge-config-42f448b180` và `val-merge-config-49cb7a0c98` (`edge_none`), `val-normalize-name-95239f00a4` (`edge_unicode`), `val-paginate-f342dc4d55` (`edge_bounds`). Cả bốn bài c đều thuộc nhóm mà lesson không nói tới. Trace không cho biết nguyên nhân; giả thuyết của mình là đổi prompt làm lời giải của model ở các tác vụ không liên quan thay đổi theo cả hai hướng (cùng nhóm vừa có b vừa có c), nên phần ngoài `chunk` giống nhiễu hơn là tác động có chủ đích. Giả thuyết này chưa được kiểm. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Chỉ 40 cặp, mỗi nhóm lỗi 5 bài, một bài đổi là 2,5 pp, nên CI 90 % rộng (−2,5 đến 27,5 pp) và p = 0,2668. Một seed, một lượt mock, không đo phương sai giữa các lượt. Hai nhóm `dedupe` và `moving_average` đều 0/5 ở cả hai nhánh nên val không cho biết gì về các nhóm này. Về thiên lệch chọn: mình chỉ thử một ứng viên và chỉ chạy val một lần, ngưỡng chọn từ dev trước khi có ứng viên, nên rủi ro winner’s curse thấp hơn so với chọn tốt nhất trong nhiều ứng viên; nhưng sau khi đã xem kết quả val thì không được sửa ứng viên trên workspace này rồi đo lại. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | CHƯA ĐO. Giảng viên đo held-out sau freeze (`results/FREEZE.json`, `ACTIVE` là v0), nên chưa có số để so với val. |
| Bước tiếp theo và cách kiểm chứng | Vì REJECT, giữ `ACTIVE` ở v0 (đã diễn tập rollback: smoke 3/3, state khôi phục). Bước tiếp: viết một ứng viên mới trong workspace mới, đổi theo hướng hẹp hơn (ví dụ `add_skill` riêng cho nhóm chunk thay vì sửa prompt chung) và thêm ứng viên cho hai cụm dev còn lại `dedupe:edge_order` và `moving_average:edge_window`; dự đoán Δpass và Δtoken trước, rồi đo trên tập val_b chưa dùng với cùng ngưỡng PREREG, và lặp lại nhiều lượt để xem c ở các nhóm không liên quan có ổn định không. Chỉ release khi gate trả ACCEPT trên bằng chứng độc lập và có duyệt. |
