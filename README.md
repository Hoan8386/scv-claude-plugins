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

1. Đọc file Excel trong thư mục `FDD`, rồi hỏi sheet cần làm và tên đồng bộ.
2. Tạo `cons/scv_cons_search_<tên>_01.js`, `_02.js`, ... theo số saved search.
3. Tạo `print/scv_<tên>.js` và `xml/pdf/scv_<tên>.xml` theo mô tả của sheet, bám theo code có sẵn trong dự án.
4. Thêm nút vào `ue/scv_ue_button.js`.
5. Liệt kê công việc đã làm, rồi hỏi thông tin để điền header các file.
6. Lập checklist upload và báo các màn hình cần deploy UE.

Dự án cần có `ue/scv_ue_button.js`, các thư mục `cons`, `print`, `xml/pdf`, `lib`, và thư mục `FDD`.

Skill không tự upload hay deploy lên NetSuite.

## Cập nhật plugin

Tăng `version` trong `.claude-plugin/plugin.json`, đẩy lên Git, rồi người dùng chạy:

```text
/plugin marketplace update scv-marketplace
```
