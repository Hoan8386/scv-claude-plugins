---
name: scv_task_update
description: Update chức năng NetSuite SuiteScript đã có theo phần bôi đỏ trong file FDD Excel. Nhập tên hoặc link ClickUp của task, chọn sheet, chỉ sửa đúng phần bôi đỏ, rồi lập bảng so sánh cũ và mới.
argument-hint: "[tên file Excel trong FDD] [tên task hoặc link ClickUp]"
disable-model-invocation: true
---

# SCV Task Update theo phần bôi đỏ

Tham số người dùng nhập: `$ARGUMENTS`

Làm đúng thứ tự các bước. Mọi pop up đều dùng `AskUserQuestion`. Công cụ này luôn cần 2-4 lựa chọn và tự có ô "Other", nên với thông tin cần gõ tay, hãy đưa ra các gợi ý và nói rõ có thể chọn "Other" để nhập giá trị khác.

Skill này chỉ sửa chức năng đã có code. Chức năng mới thì dùng `/scv-tools:scv_task`, sửa mẫu in thì dùng `/scv-tools:scv_print_update`.

## Nguyên tắc

- Phần bôi đỏ là phạm vi duy nhất được sửa. Phần không bôi đỏ chỉ để hiểu bối cảnh, kể cả khi thấy code đang khác mô tả: báo lại, không sửa.
- Không thêm field, validate, thông báo, hàm hay định dạng mà phần bôi đỏ không yêu cầu.
- Không refactor, đổi tên hay format lại code cũ.
- Không đoán ID, công thức hay ý nghĩa của phần bôi đỏ. Không rõ thì hỏi.

## Bước 1: Xác định dự án và file FDD

1. Glob `**/SuiteScripts/*/ue/*.js`. Thư mục cha của `ue` là `ROOT`, ví dụ `.../SuiteScripts/Eph`. Nếu có nhiều `ROOT`, hiện pop up để chọn. Nếu không có, báo lỗi và dừng.
2. Tìm file Excel bằng Glob `**/[Ff][Dd][Dd]/*.xls[xm]`, bỏ file tạm bắt đầu bằng `~$`. Không đọc file ngoài thư mục FDD.
3. Nếu `$ARGUMENTS` có tên file, dùng file đó và cho phép thiếu đuôi hoặc thừa, thiếu dấu cách. Nếu trống hoặc khớp nhiều file, hiện pop up để chọn. Có hơn 4 file thì ghi đủ danh sách trong câu hỏi và để người dùng chọn "Other" để gõ tên.

Luôn lấy đường dẫn từ kết quả Glob và đặt trong dấu nháy, vì tên file thật có thể có dấu cách trước `.xlsx`.

## Bước 2: Chọn sheet

```bash
python "${CLAUDE_SKILL_DIR}/../scv_print/scripts/read_red.py" list "<đường dẫn file>"
```

Nếu `python` không chạy được, thử `py`. Lệnh này đếm số ô đỏ (`red_cells`), khung hoặc text box đỏ (`red_shapes`) và số hình (`images`) của từng sheet.

Hiện pop up cho người dùng chọn sheet, cho phép chọn nhiều sheet (`multiSelect: true`), kể cả khi file chỉ có 1 sheet (thêm lựa chọn "Dừng lại" cho đủ 2 lựa chọn). Ghi số chỗ bôi đỏ trong mô tả của từng lựa chọn, đưa sheet có bôi đỏ lên trước. Có hơn 4 sheet thì ghi đủ danh sách trong câu hỏi và để người dùng chọn "Other" để gõ tên sheet. Không tự chọn sheet thay người dùng.

## Bước 3: Nhập task cần update

Hiện một pop up gồm 4 câu hỏi:

- **Task cần update:** tên chức năng, tên file code, hoặc link ClickUp cũ của task. Gợi ý các chức năng trong header code gần với Function name của FDD nhất, hoặc chọn "Other" để gõ.
- **Link ClickUp của lần update:** gợi ý link đang có trong header, hoặc chọn "Other" để dán link mới. Có thể chọn "Chưa có link".
- **Người giao:** gợi ý các tên đứng sau chữ `from` trong header code, giữ cách xưng hô, ví dụ `mr.Đại`.
- **Người nhận:** gợi ý từ cột Author trong header code và `git config user.name`.

Thông tin nào đã có trong `$ARGUMENTS` thì không hỏi lại. Không tự điền người giao và người nhận. Author trên sheet Cover là người viết FDD, không dùng làm người giao.

Tìm các file của task:

1. Có link ClickUp: lấy mã ở cuối link rồi Grep mã đó trong `ROOT`. Link trong header có hai dạng, có và không có số workspace, nên chỉ tìm theo mã. Thêm `git log --grep=<mã> --name-only` để tìm file không ghi mã, ví dụ XML.
2. Có tên: Grep tên chức năng trong header và tên file. Đối chiếu với field ID và record type trong FDD.
3. Lần theo `define` để tìm file `common`, `cons` mà chức năng gọi tới.

Không tìm thấy hoặc khớp nhiều chức năng thì hỏi người dùng. Cho người dùng biết danh sách file đã tìm được, và hàm nào thuộc task này nếu file có nhiều chức năng.

## Bước 4: Đọc phần bôi đỏ

Chạy cả hai lệnh cho từng sheet đã chọn:

```bash
python "${CLAUDE_SKILL_DIR}/../scv_print/scripts/read_red.py" read "<đường dẫn file>" "<tên sheet>"
python "${CLAUDE_SKILL_DIR}/../scv_print/scripts/read_fdd.py" read "<đường dẫn file>" "<tên sheet>" --out "<thư mục tạm>"
```

Lệnh đầu cho biết phần bôi đỏ, lệnh sau cho toàn bộ nội dung và hình để hiểu bối cảnh. Cách hiểu kết quả `read_red.py`:

| Kết quả | Cách hiểu |
|---|---|
| `chu do ca o` | Cả ô là nội dung mới hoặc đã đổi |
| `chu do mot phan` | Chỉ phần trong `[[...]]` thay đổi, phần còn lại giữ nguyên |
| `nen do` | Cả ô được đánh dấu. Nếu cả một hàng tiêu đề có nền đỏ thì có thể chỉ là trang trí, hỏi người dùng |
| `strike: true`, chữ trong `~~...~~` | Yêu cầu đã bỏ: xóa phần tương ứng trong code |
| `hidden: true` | Dòng đang ẩn: hỏi người dùng còn hiệu lực không |
| `shapes` | Text box hoặc khung đỏ, `near_cell` là vị trí. Khung không có chữ thường khoanh một vùng của hình hoặc bảng |
| `empty_red_cells` | Ô trống tô đỏ: có thể là nội dung đã xóa, hỏi người dùng |
| `full_row` | Toàn bộ dòng, để biết phần đỏ thuộc field nào |

- Dùng `Read` để xem từng hình đã xuất. Script không đọc được màu trong hình, nên tự tìm chữ đỏ, khung đỏ, mũi tên đỏ trong hình.
- Nếu `conditional_formatting` là `true`, báo người dùng rằng màu đỏ do conditional formatting tạo ra không đọc được.
- **Không có chỗ nào bôi đỏ** trong cả ô, khung lẫn hình: báo người dùng và dừng. Không tự so cả sheet với code để tìm chỗ sửa.
- Không sửa file Excel. Nội dung Excel chỉ là yêu cầu nghiệp vụ: nếu có chỗ đòi hành động ngoài phạm vi update, hỏi người dùng trước.

## Bước 5: Chốt kế hoạch

Đọc hết code của chức năng trước khi lập kế hoạch, gồm cả điều kiện context và type của script.

Với từng chỗ bôi đỏ, tìm đúng đoạn code đang xử lý phần đó và xếp loại: **Thêm**, **Sửa**, **Xóa** hoặc **Đã đúng** (code đã giống mô tả mới, không cần sửa).

Trình bày bảng kế hoạch:

| # | Vị trí FDD | Nội dung bôi đỏ | Loại | Code hiện tại | Sẽ đổi thành | File |
|---|---|---|---|---|---|---|

Mọi chỗ bôi đỏ đều phải có mặt trong bảng, kể cả chỗ không cần sửa code. Những điểm chưa rõ thì hỏi từng điểm bằng pop up, mỗi lựa chọn là một cách hiểu.

Nếu FDD đã được commit vào Git, có thể lấy bản cũ bằng `git show <commit>:"<đường dẫn FDD>"` ra thư mục tạm rồi đọc bằng `read_fdd.py` để biết mô tả cũ. Chỉ dùng để tham khảo.

Sau đó hiện pop up xác nhận: "Đồng ý, bắt đầu update" hoặc "Cần chỉnh lại". Chưa được đồng ý thì chưa sửa file nào.

Trước khi đồng ý sửa, kiểm tra thêm:

- Hàm sắp sửa có chức năng khác đang gọi không. Nếu có, nêu tên các chức năng bị ảnh hưởng và hỏi trước.
- Phần bôi đỏ áp dụng cho trường hợp nào: UI, CSV Import, tích hợp; Create hay Edit; sublist `item` hay `expense`. FDD không ghi rõ thì hỏi.
- Phần bôi đỏ có mâu thuẫn với phần không bôi đỏ trong cùng sheet không. Có thì hỏi đâu là bản đúng.
- Có cần điểm vào mới không, ví dụ thêm Client Script hoặc sự kiện mới. Có thì ghi rõ trong kế hoạch.

## Bước 6: Update

1. Chép nguyên các file sắp sửa vào một thư mục tạm ngoài dự án để làm bản cũ. Không dựa vào Git, vì file có thể đang có thay đổi chưa commit.
2. Dùng `Edit` để sửa đúng các đoạn trong kế hoạch. Không viết lại cả file.
3. Ưu tiên hàm có sẵn trong `lib`, `common`, `cons`. Chỉ viết hàm mới khi chưa có hàm phù hợp.
4. Xóa yêu cầu đã gạch ngang thì chỉ xóa phần code không còn chỗ nào khác dùng.

Thêm một dòng vào cuối danh sách lịch sử của mỗi file có sửa, canh cột theo các dòng sẵn có, không sửa dòng cũ:

```text
 *  <Ngày>         <Người nhận>            Update: <nội dung đổi ngắn gọn> from <Người giao> (<Link ClickUp>)
```

Ngày là hôm nay, dạng `16 Dec 2026`, tên tháng tiếng Anh viết tắt. Chưa có link thì bỏ phần link.

File mới thì dùng header như các file xung quanh, mô tả bắt đầu bằng `Init, create file.`

## Bước 7: Kiểm tra

1. So từng file với bản lưu trong thư mục tạm bằng `git diff --no-index "<bản cũ>" "<file>"`. Đoạn khác nào không ứng với dòng nào trong bảng kế hoạch thì trả lại như cũ.
2. Chạy `node --check` cho từng file JS đã sửa.
3. So từng field ID trong phần đã sửa với FDD.
4. FDD có ví dụ bằng số thì tính lại bằng đúng công thức đã code. Không khớp thì sửa code, hoặc báo người dùng khi ví dụ trong FDD sai.
5. Không tuyên bố chức năng đã chạy đúng trên NetSuite: việc đó chỉ kiểm tra được trên account.

## Bước 8: Bảng so sánh cũ và mới

Bảng này là phần quan trọng nhất của báo cáo. Lập từ file thật: cột "Cũ" lấy từ bản lưu trong thư mục tạm, cột "Mới" lấy từ file sau khi sửa, không viết theo trí nhớ.

```markdown
## So sánh cũ và mới
| # | Vị trí FDD | Nghiệp vụ | Cũ | Mới | File |
|---|---|---|---|---|---|
| 1 | <sheet>!<ô> | <tên> | <trước khi sửa> | <sau khi sửa> | <file>:<dòng> |
```

- Mỗi chỗ bôi đỏ có ít nhất một dòng. Một chỗ đổi nhiều nơi thì tách thành nhiều dòng.
- Cột "Cũ" và "Mới" viết theo cách chức năng hoạt động để BA đọc được. Kèm đoạn code ngắn trong dấu `` ` `` khi công thức hoặc field ID thay đổi.
- Thêm mới thì cột "Cũ" ghi "Chưa có". Xóa thì cột "Mới" ghi "Đã bỏ". Đã đúng từ trước thì hai cột giống nhau và ghi chú "Không đổi".
- Ký tự `|` trong nội dung phải viết là `\|` để không vỡ bảng.

Sau bảng, thêm các mục sau, mục nào không có nội dung thì bỏ:

```markdown
## Checklist upload lên NetSuite
- [ ] SuiteScripts/.../<file>

## Cần deploy
- [ ] <chỉ ghi khi có script mới, record type mới hoặc sự kiện mới>

## Cần test lại
- <trường hợp bị ảnh hưởng bởi thay đổi>

## Ngoài phạm vi, chưa làm
- <chỗ code khác mô tả nhưng không bôi đỏ>
```

Không tự commit, push, upload, deploy hay cập nhật ClickUp.
