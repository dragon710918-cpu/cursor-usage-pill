# Cursor 用量膠囊

在 Windows 桌面顯示 Cursor 用量百分比與重置倒數的小工具。讀取本機 Cursor 登入狀態，不會上傳帳號密碼。

## 需求

- Windows 10 / 11
- 已安裝並登入 [Cursor](https://cursor.com)
- Python 3.11+（安裝時請勾選 **tcl/tk and IDLE**）

## 使用方式

1. 下載或 clone 本專案
2. 雙擊 `開啟用量膠囊.bat`
3. 拖曳可移動位置；按右上角 `×` 關閉

首次執行若沒有 `cursor-icon.png`，會自動從本機 Cursor 安裝目錄提取圖示。

## 公司電腦安裝

```powershell
git clone https://github.com/dragon710918-cpu/cursor-usage-pill.git
cd cursor-usage-pill
.\opening-usage-pill.bat
```

若公司網路限制 `cursor.com` API，用量可能無法顯示，但程式仍可啟動。

## 注意

- 僅供個人帳號查看自己的 Cursor 用量
- 不修改 Cursor 程式本身
- `window-position.json` 為本機位置設定，不會被 git 追蹤
