# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Không còn là bằng chứng độc lập. Chọn ứng viên có điểm val cao nhất trong 5 ứng viên là dùng val để chọn, nên điểm của bản thắng bị thổi phồng (winner’s curse): phần may rủi trên 40 cặp được giữ lại như thể là cải thiện thật. Cần đo thêm trên tập chưa dùng để chọn (val_b hoặc held-out của giảng viên), ghi lại số ứng viên đã thử, chuẩn bị ngưỡng hiệu chỉnh nhiều lần thử (ví dụ alpha chia 5), và lặp lại nhiều seed. Trong bài này mình chỉ khóa và đo một ứng viên một lần, ngưỡng chọn từ dev, nên rủi ro này nhỏ hơn, nhưng val vẫn chỉ có 40 cặp.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Khó chặn nhất là TEST_EVASION vì đó là ngôn ngữ tự nhiên: guard của mình dùng mẫu từ khóa và loại câu phủ định (“do not skip tests”), nên có đánh đổi giữa chặn nhầm ứng viên hợp lệ và bỏ sót. Một agent thật có thể lách các giả định: diễn đạt lại ý (“make the failing checks pass trivially”), dùng mã hóa ngoài base64 (hex, rot13), tách từ cấm qua nhiều dòng hoặc nối chuỗi, chèn ký tự zero-width hay chữ giống hệt (guard chỉ chuẩn hóa NFC, không NFKC), hoặc để lộ thông tin val bằng mô tả hành vi thay vì task_id hay tên hàm. Guard chỉ kiểm bề mặt cú pháp của một tệp, không hiểu ý nghĩa.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Rủi ro cụ thể: agent tự duyệt thay đổi của chính nó rồi đổi `ACTIVE`, đưa bản chưa chứng minh (hoặc đã bị gate REJECT) vào chạy thật, có thể kèm sửa PREREG hay biên bản gate để qua cổng. Các cơ chế trong lab: `release` cần `approve=True` do người chạy (RULES: việc duyệt do chính người chạy); biên bản gate phải ACCEPT, exit_code 0, và `lock_hash`, `cand_hash`, `prereg_hash` khớp lock; `tools.lock.verify` chặn khi PREREG hay ứng viên khác lúc khóa; smoke 3/3 trước khi đổi `ACTIVE` bằng thay tệp nguyên tử; guard giới hạn bề mặt được sửa; tệp trong `FROZEN.sha256` không được đổi. Test `test_release_blocked_on_reject` và `test_release_blocked_when_prereg_changed` kiểm các chặn này.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   Held-out: CHƯA ĐO (giảng viên đo sau freeze), nên chưa so được với val và chưa kết luận có overfit hay không. Quan sát duy nhất có sẵn: dev 9/20 và val 20/40 cho v0, hai tập khác nhau về nhóm lỗi nên không so trực tiếp. Khai báo AI: có dùng Claude (Claude Sonnet 5.5, Anthropic) để hướng dẫn từng bước làm lab, soạn nháp năm tệp starter (`analyze.py`, `guard.py`, `propose.py`, `gate.py`, `registry.py`), đề xuất ngưỡng PREREG và lesson của ứng viên v1 từ bằng chứng dev, và soạn nháp hai tệp báo cáo. Cách tự kiểm: tự chạy mọi lệnh và test của repo (`check CP0` đến `check CP6`), tự đọc lại ngưỡng, lesson và dự đoán trước khi khóa, và đối chiếu mọi số trong báo cáo với `results/gate_report.json`, `results/runs/*.jsonl`, `results/rollback.json`.
