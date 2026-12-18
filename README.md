# SCV Claude Plugins

Plugin Claude Code cho các dự án NetSuite của SCV.

## Cài đặt

Trong Claude Code, chạy:

```text
/plugin marketplace add <github-owner>/scv-claude-plugins
/plugin install scv-tools@scv-marketplace
```

Cần cài Python 3 và Node.js.

## Skill `scv_print`

Tạo form in PDF từ file FDD Excel:

```text
/scv-tools:scv_print 14yhnhmhdmc.xlsx
```

Skill sẽ lần lượt:

1. Bổ sung các file dùng chung còn thiếu vào dự án, không ghi đè file đã có.
2. Đọc file Excel trong thư mục `FDD`, rồi hỏi sheet cần làm và tên đồng bộ.
3. Tạo `cons/scv_cons_search_<tên>.js` nếu có 1 saved search, hoặc `_01.js`, `_02.js`, ... nếu có từ 2 saved search.
4. Tạo `print/scv_<tên>.js` và `xml/pdf/scv_<tên>.xml` theo mô tả của sheet, bám theo code có sẵn trong dự án.
5. Thêm nút vào `ue/scv_ue_button.js`.
6. Liệt kê công việc đã làm, rồi hỏi thông tin để điền header các file.
7. Lập checklist upload và báo các màn hình cần deploy UE.

Dự án cần có thư mục `src/FileCabinet/SuiteScripts` và thư mục `FDD`.

### File dùng chung

Thư mục `skills/scv_print/templates` chứa các file được chép vào dự án khi còn thiếu:

| Thư mục | File |
|---|---|
| `ue` | `scv_ue_button.js` (chưa có màn hình nào) |
| `sl` | `scv_sl_print.js` |
| `common` | `scv_common_ui.js`, `scv_common_ext_performent.js` |
| `lib` | `scv_lib_pdf.js`, `scv_lib_amount_in_word.js`, `scv_lib_function.js` |
| `cons` | `scv_cons_file.js`, `scv_cons_format.js`, `scv_cons_subsidiary.js` (chỉ có Company), `scv_cons_role.js`, `scv_cons_record.js`, `scv_cons_search.js`, `scv_cons_crypto.js`, `scv_cons_currency.js`, `scv_cons_datastore.js` |
| `olib` | `big.js` |
| `css` | `scv_pdf_print.css` |
| `font` | `arial/*.ttf`, `times/*.ttf` |

Khi tạo `scv_cons_file.js`, `FolderRoot` được đặt theo tên thư mục dự án.

Có thể kiểm tra trước mà không tạo file:

```text
python skills/scv_print/scripts/ensure_shared.py check <ROOT>
```

Thư mục `skills/scv_print/examples` chứa ví dụ để skill học cấu trúc khi dự án chưa có form in nào. Các file này không được chép vào dự án.

Skill không tự upload hay deploy lên NetSuite.

## Skill `scv_task`

Làm task NetSuite theo file FDD Excel, đúng mô tả và không tự ý thêm:

```text
/scv-tools:scv_task "ECO-FDD - Bill Credit.xlsx"
```

Skill sẽ lần lượt:

1. Tìm file Excel trong thư mục `FDD`, rồi hỏi sheet cần làm.
2. Hỏi link ClickUp, người giao và người nhận task.
3. Đọc mô tả, xem code hiện có, rồi đưa bảng yêu cầu và các điểm FDD chưa rõ để người dùng chốt.
4. Viết code sau khi được đồng ý, kèm dòng lịch sử ở header từng file.
5. Đối chiếu lại với FDD, rồi lập checklist upload và deploy.

Skill dùng chung `skills/scv_print/scripts/read_fdd.py`. Skill không tự commit, upload hay deploy.

## Skill `scv_move`

Move code của một task từ Sandbox sang Production theo link ClickUp:

```text
/scv-tools:scv_move https://app.clickup.com/t/3773072/14yhnhmjhm0 "E:\SCV\ECHOSHOP_SB" "E:\SCV\ECHOSHOP_PRO"
```

Skill sẽ lần lượt:

1. Tìm các file của task ở SB theo mã task trong header và commit.
2. So với PROD, phát hiện file còn thiếu, file khác nhau và file lẫn code của task khác.
3. Đưa kế hoạch để người dùng chốt, rồi chỉ chuyển phần code thuộc task.
4. Lập checklist chuẩn bị, upload, deploy và test trên PROD.

Skill không ghi đè file đã có ở PROD, không sửa SB, không tự commit, upload hay deploy.

## Skill `scv_print_update` và `scv_task_update`

Update mẫu in hoặc chức năng đã có, theo phần bôi đỏ trong file FDD:

```text
/scv-tools:scv_print_update "ECOPH_SCV_FDD_Work_Order_Printing_Format.xlsx" print_packing_wo
/scv-tools:scv_task_update "ECO-FDD - Bill Credit.xlsx" https://app.clickup.com/t/3773072/<mã task>
```

Skill sẽ lần lượt:

1. Hỏi sheet, kèm số chỗ bôi đỏ của từng sheet.
2. Hỏi tên mẫu in hoặc task cần update, link ClickUp, người giao và người nhận.
3. Đọc phần bôi đỏ, đưa bảng kế hoạch để người dùng chốt, rồi chỉ sửa đúng phần đó.
4. Lập bảng so sánh cũ và mới, kèm checklist upload.

Nhận biết được chữ đỏ (cả ô hoặc một phần ô), nền đỏ, text box và khung vẽ màu đỏ. Không nhận biết được màu do conditional formatting tạo ra. Sheet không có chỗ nào bôi đỏ thì skill dừng lại.

## Skill `explain_task`

Giải thích task trong file FDD bằng lời dễ hiểu và mô tả hướng làm:

```text
/scv-tools:explain_task "ECO-FDD - Bill Credit.xlsx"
```

Kết quả gồm tóm tắt, cách chức năng chạy, ví dụ, các bước và file cần làm, điểm cần hỏi lại, rủi ro và trường hợp cần test. Skill chỉ đọc, không sửa code.

## Cập nhật plugin

Tăng `version` trong `.claude-plugin/plugin.json`, đẩy lên Git, rồi người dùng chạy:

```text
/plugin marketplace update scv-marketplace
```
