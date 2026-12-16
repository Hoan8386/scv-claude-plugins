---
name: scv_move
description: Move code của một task từ Sandbox sang Production theo link ClickUp. Tìm các file của task ở SB, so với PROD, chỉ chuyển phần code thuộc task, rồi lập checklist upload và deploy.
argument-hint: "[link ClickUp] [thư mục SB] [thư mục PROD]"
disable-model-invocation: true
---

# SCV Move từ SB sang PROD

Tham số người dùng nhập: `$ARGUMENTS`

Làm đúng thứ tự các bước. Mọi pop up đều dùng `AskUserQuestion`. Công cụ này luôn cần 2-4 lựa chọn và tự có ô "Other", nên với thông tin cần gõ tay, hãy đưa ra các gợi ý và nói rõ có thể chọn "Other" để nhập giá trị khác.

## Nguyên tắc

PROD là hệ thống đang chạy thật. Chuyển dư code của task khác là đưa lên phần chưa được test hoặc chưa được duyệt. Vì vậy:

- Chỉ chuyển code thuộc task được yêu cầu. Không đồng bộ cả file, cả thư mục cho "giống SB".
- Không ghi đè file đã có ở PROD. File đó có thể có sửa đổi riêng mà SB không có.
- Không sửa, refactor hay chữa lỗi trong lúc move. Thấy lỗi thì báo.
- Không sửa gì ở SB. Không chuyển `project.json`, `suitecloud.config.js`, `src/manifest.xml`, `src/deploy.xml`.
- Không phân biệt được một đoạn code thuộc task nào thì hỏi, không đoán.

## Bước 1: Nhập thông tin

Cần 3 thông tin: link ClickUp, thư mục SB, thư mục PROD. Thông tin nào đã có trong `$ARGUMENTS` thì không hỏi lại. Phần còn thiếu thì hỏi trong một pop up:

- **Link ClickUp:** gợi ý các link mới nhất trong header code ở SB, hoặc chọn "Other" để dán link.
- **Thư mục SB và PROD:** gợi ý các thư mục có `suitecloud.config.js` ở gần thư mục đang mở. Tên chứa `SB` là Sandbox, tên chứa `PRO` là Production. Có thể đưa thư mục dự án hoặc thư mục cha của nó.

Nếu chưa có quyền đọc một trong hai thư mục, nhờ người dùng thêm bằng `/add-dir <đường dẫn>`.

## Bước 2: Quét

```bash
python "${CLAUDE_SKILL_DIR}/scripts/move_task.py" scan "<link ClickUp>" "<thư mục SB>" "<thư mục PROD>"
```

Nếu `python` không chạy được, thử `py`. Lệnh này chỉ đọc. Kết quả gồm:

| Trường | Ý nghĩa |
|---|---|
| `sb`, `prod` | Tên dự án, `authId`, commit cuối, file chưa commit |
| `commits` | Commit ở SB có mã task. `bulk: true` là commit gộp nhiều file, không dùng để suy ra file của task |
| `files` | File thuộc task, trạng thái so với PROD, lịch sử header, task khác trong cùng file |
| `sb_commits` | Các commit đã sửa file ở SB, kể cả commit không ghi mã task |
| `custom_ids` | ID custom field, record, script mà file dùng |
| `check_hard_code` | Dòng có thể chứa internal ID hoặc địa chỉ riêng của SB |
| `dependencies_not_identical` | File được `define` mà PROD chưa có hoặc đang khác |

Kiểm tra trước khi đi tiếp:

- `projectname` và `authId` phải khớp vai trò SB và PROD. Nếu có dấu hiệu bị đảo ngược, dừng và hỏi.
- Không tìm thấy file nào: báo người dùng, hỏi tên chức năng hoặc danh sách file. Không tự đoán.
- Commit cuối của PROD cho biết bản PROD ở máy lấy về lúc nào. Nhắc người dùng kéo code mới nhất từ account PROD nếu người khác có thể đã sửa sau đó.

## Bước 3: Phân loại từng file

Đọc nội dung từng file ở SB và PROD, kể cả file có trạng thái giống nhau, rồi xếp loại:

| Loại | Điều kiện | Cách chuyển |
|---|---|---|
| **Đã có** | PROD giống SB | Không làm gì |
| **Chép nguyên** | PROD chưa có, file ở SB chỉ có code của task này | Chép bằng script |
| **Tách code** | PROD chưa có, file ở SB lẫn code của task khác | Tạo file chỉ gồm phần của task này |
| **Ghép code** | PROD đã có nhưng khác SB | Thêm đúng phần của task này vào file PROD |

Cách xác định đoạn nào thuộc task:

1. Xem `git show <commit>` của các commit trong `commits`.
2. Xem tiếp các commit sau đó trong `sb_commits`, vì task thường được sửa thêm bằng commit không ghi mã task. Đọc diff để biết commit đó sửa tiếp task này hay làm task khác. Luôn chuyển bản mới nhất của task, không phải bản ở commit đầu tiên.
3. Đối chiếu header: `other_tasks_in_sb`, và các dòng có `this_task: false`, kể cả dòng không ghi link.

File nằm trong `files` chỉ vì cùng commit (`found_by` không có "ma task trong file") có thể không thuộc task. Đọc diff rồi mới quyết định.

Với `dependencies_not_identical`:

- PROD chưa có và phần code của task cần tới: phải chuyển cùng. Nếu file đó thuộc task khác, hỏi người dùng.
- PROD đã có nhưng khác: kiểm tra các hàm mà task gọi đã có ở PROD và cùng hành vi chưa. Đủ rồi thì không động vào. Thiếu thì chỉ thêm hàm còn thiếu.
- Chỉ phần code của task khác dùng tới: bỏ qua.

Những khác biệt ở PROD trông như cố ý (code bị comment, điều kiện riêng, file có `prod_uncommitted`) thì không tự sửa lại cho giống SB. Đưa vào câu hỏi ở Bước 4.

## Bước 4: Chốt kế hoạch

Trình bày:

1. Dòng xác nhận hướng chuyển: `<projectname SB>` sang `<projectname PROD>`, kèm đường dẫn.
2. Bảng kế hoạch, gồm cả file không cần chuyển:

   | # | File | Loại | Phần sẽ chuyển | Phần bỏ lại (task khác) |
   |---|---|---|---|---|

3. Với loại **Tách code** và **Ghép code**, cho xem diff dự kiến.
4. Điểm cần quyết định, hỏi từng điểm bằng pop up.

Sau đó hiện pop up xác nhận: "Đồng ý, chuyển sang PROD" hoặc "Cần chỉnh lại". Chưa được đồng ý thì chưa ghi gì vào thư mục PROD.

## Bước 5: Chuyển code

**Chép nguyên:** dùng script để giữ đúng encoding và kiểu xuống dòng. Script từ chối nếu file đã có ở PROD.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/move_task.py" copy "<thư mục SB>" "<thư mục PROD>" "src/FileCabinet/SuiteScripts/.../<file>.js"
```

**Tách code:** chép bằng lệnh trên, rồi dùng `Edit` để bỏ phần của task khác: dòng header, module trong `define`, tham số hàm tương ứng, hàm và chỗ gọi, tên trong `return`. Số module và số tham số của `define` phải khớp đúng thứ tự.

**Ghép code:** dùng `Edit` trên file PROD, chỉ thêm đúng phần của task và dòng header của task. Giữ nguyên mọi dòng khác của PROD.

Giữ nguyên ngày, Author và link trong header như ở SB. Không thêm dòng "move to PROD" trừ khi người dùng yêu cầu.

## Bước 6: Kiểm tra

1. `git status --short` ở PROD: chỉ có file trong kế hoạch thay đổi, cộng với các file đã sửa dở từ trước.
2. Đọc `git diff` và các file mới: không còn code, module hay header của task khác, không mất dòng nào của PROD.
3. Chạy `node --check` cho từng file JS đã tạo hoặc sửa.
4. Chạy lại `scan`. Mọi module trong `define` của các file đã chuyển phải có ở PROD. File loại Tách hoặc Ghép vẫn báo "khac nhau" là bình thường.
5. Xem `check_hard_code` và các ID số trong phần đã chuyển: internal ID của SB có thể khác PROD. Không tự đổi, đưa vào checklist.

## Bước 7: Báo cáo và checklist

Đường dẫn tính từ `src/FileCabinet`. Mục nào không có nội dung thì bỏ, trừ mục deploy.

```markdown
## Đã chuyển
| File | Loại | Nội dung |
|---|---|---|

## 1. Chuẩn bị trên PROD
- [ ] Có field/record/list: <custom ID mà phần code đã chuyển dùng>
- [ ] Kiểm tra internal ID: <file:dòng>, SB đang dùng <giá trị>

## 2. Upload lên File Cabinet (theo thứ tự)
- [ ] lib, cons, common: ...
- [ ] xml, css: ...
- [ ] ue, cs, sl, mr, ss, ...: ...

## 3. Deploy
- [ ] <file>: tạo Script record (<loại script>), deploy lên <record type>, Status = Released

## 4. Test trên PROD
- [ ] <trường hợp chính của chức năng>

## Chưa chuyển
- <file hoặc đoạn code>: thuộc task <mã>
```

Quy tắc cho checklist:

- Upload file được dùng chung trước, file điểm vào sau, để script không bị lỗi thiếu module.
- File điểm vào chưa có ở PROD thì cần tạo Script record và deployment. File đã có ở PROD thường chỉ cần upload, nhưng repo không chứng minh được script đã deploy, nên ghi "kiểm tra đã deploy lên <record type>".
- Suy ra record type từ tên file và nội dung, ví dụ `vendbill` là Vendor Bill, `check` là Check. Không chắc thì ghi "cần xác nhận theo deployment ở SB".
- Script ID, deployment ID, Audience, Execution Context và script parameter: ghi "lấy giống SB". Không tự đặt ID. Nếu code gọi tới `customscript_...` hoặc `customdeploy_...` thì nêu rõ ID phải trùng.
- File ở loại "Đã có" vẫn nhắc kiểm tra đã upload lên account PROD chưa, vì có trong thư mục không có nghĩa là đã upload.

Không tự commit, push, upload hay deploy lên NetSuite. Không cập nhật ClickUp.
