# 赞助名单自动更新

有人在爱发电付款、留言里写了 VRChat 名字，名单就自己加上，地图每 5 分钟来读一次。
跑在 GitHub 的服务器上，免费，不用开电脑，也不用重新上传地图。

名单网址：https://csjxiao.github.io/longqi-sponsors/list.txt

付款到进名单一般 10～30 分钟（GitHub 的定时会晚几分钟，网页也有几分钟缓存）。

## 第一次要做的

1. **建仓库**：登录 github.com → 右上角 `+` → New repository → 名字 `longqi-sponsors` → 选 **Public** → Create。
2. **传文件**：把这个文件夹里的东西全部放进仓库（`.github` 文件夹也要）。
3. **填钥匙**：
   - 爱发电那边：打开 https://afdian.com/dashboard/dev ，复制 `user_id`，再生成一个 Token。
   - GitHub 那边：仓库的 Settings → Secrets and variables → Actions → New repository secret，加两条：
     - 名字 `AFDIAN_USER_ID`，内容填 user_id
     - 名字 `AFDIAN_TOKEN`，内容填 Token
   - Token 只贴在这里，别发给任何人。
4. **开网页**：Settings → Pages → Source 选 **GitHub Actions**。
5. **跑一次**：Actions → 更新赞助名单 → Run workflow。打勾以后，点进去能看到"地图里填的名单网址"。
6. **填进地图**：Unity 里 `Tools > SponsorKit > 设置赞助` → 名单网址 → 写进当前场景 → 保存，上传这一次。

## 以后

- 平时什么都不用管。
- 有人留言没写名字：运行记录里会写订单尾号，去爱发电看是谁，把名字加进 `extra.txt`。
- 加朋友（有特效、不上名单）：写进 `friends.txt`。也不用重新上传地图。
- 不想显示某个名字：写进 `hide.txt`。
- 这三个文件在 GitHub 网页上点铅笔就能改，手机也行，改完几分钟生效。

## config.json

- `plans`：只算这些方案的订单，填方案编号（方案购买页网址里 `plan_id=` 后面那一串）。空着就按金额算。
- `min_amount`：没写方案编号时，付款到这个数才算；写了方案编号时，管"自选金额"的最低数。
- `allow_shrink`：名单一下子少了一半以上会先停住，防止爱发电出错把名单清空。真要大删时改成 true。

## 要知道的

- 仓库是公开的，名单上的名字谁都能看到（本来也写在船帆上）。运行记录里不会出现名字和留言。
- 爱发电的人改了 VRChat 名字，名单要跟着改：旧名写进 `hide.txt`，新名写进 `extra.txt`。
