# 酒旅实习监控

给 Jessie 看的吉隆坡实习列表。学校要求雇主和酒旅或款待业有关，所以这里只留这几类：

- 常规酒店、度假村、服务式公寓的实习。餐饮、厨房、烘焙、宴会岗位不要，豪华酒店也一样
- Agoda、Trip.com、Klook 这类 OTA 的任意实习
- 人在马来西亚的邮轮、旅游、赛事、会展公司的任意实习。销售代理也算
- TikTok / ByteDance 里和酒旅或本地服务有关的实习

地点上，酒店和 OTA 仍是吉隆坡和巴生谷。邮轮和会展人在马来西亚其他州也留，但扫描不会为此把那个州的全部职位拉下来，只按公司名再搜一小次。实习时间要能落在 **2027 年 1 月 1 日到 7 月 31 日**；广告没写日期的会留下来，并标成「日期未写明」。

简历里的电话和邮箱不会放进这个仓库。

## 看岗位

页面地址（Pages 打开之后）：

https://jasonji96.github.io/shuoji-jobs/

第一次打开仓库设置，把 Pages 的来源选成 `main` 分支的 `/web`。选好后上面的地址才会生效。

本地看同一份页面：

```bash
python3 -m http.server -d web 8000
```

然后打开 http://127.0.0.1:8000 。直接双击 `web/index.html` 读不到数据。

## 手动跑一轮

打开 [扫描实习岗位](https://github.com/JasonJi96/shuoji-jobs/actions/workflows/scan.yml)，点 Run workflow。

回溯天数留空时：还没有成功记录就回溯 30 天，之后回溯 4 天（3 天再加 1 天重叠，避免卡在边界上漏掉）。JobStreet 只有 1、3、7、14、31 这几档，扫描会选能盖住这个窗口的最小一档，所以 4 天会用 7 天。

跑完后，Actions 会把 `web/data/jobs.json` 提交回当前分支。刷新页面就能看到。

## 自动节奏

每天 09:00（上海）检查一次。距上次成功不足 3 天就直接退出，不会调用 Apify。满 3 天才真正扫描。

## 配置 Apify

LinkedIn、Hiredly、Jobstreet、Prosple 走 Apify。Graduan 直接读它的公开页面。

仓库的 Actions 读 Secret `APIFY_TOKEN`。这个仓库的云端代理权限写不了 Secret，需要在 GitHub 上加一次：

Settings → Secrets and variables → Actions → New repository secret，名字填 `APIFY_TOKEN`。

Token 在 [Apify Integrations](https://console.apify.com/settings/integrations) 里创建。不要把 token 写进仓库或对话。

没有这个 Secret 时，定时任务里的 Apify 渠道会失败；Graduan 和 Hiredly 的公开页面仍然可以跑。

Prosple 会拦机房 IP。扫描用 Apify 的住宅代理打开雇主页。住宅代理也被拦住时，这一路记失败，其他渠道照常更新。

仓库里的 `web/data/jobs.json` 已经是近 30 天的第一轮结果。定时任务要等 Secret 配好才会自己续上。

## 改规则

雇主品牌、搜索词、Prosple 雇主页都在 [profile/rules.yaml](profile/rules.yaml)。改完后手动跑一轮就会生效。

## 其他城市

上海、深圳只扫 LinkedIn，规则在 [profile/city_linkedin.yaml](profile/city_linkedin.yaml)。这一套不读吉隆坡的雇主名单。全量按「实习」和 internship 把城市里的职位拉下来，入表前再按她的专业留下酒店、旅游、OTA、邮轮、赛事、会展，并去掉餐饮标题、管培和实习窗口对不上的岗位。加城市时在这份文件的 `cities` 里加名称、LinkedIn 地点编号和地点词。

## 本地扫描

```bash
pip install -r requirements.txt
APIFY_TOKEN=你的token python3 -m scanner --lookback-days 30
```

筛选规则有固定样例测试，不依赖 Apify：

```bash
pip install -r requirements-dev.txt
python3 -m pytest
```
