from __future__ import annotations

import re
from typing import Any

_NOISE_EXACT = {
    "首页",
    "推荐",
    "职位",
    "公司",
    "校园",
    "海归",
    "海外",
    "无障碍专区",
    "APP",
    "App",
    "资讯",
    "有了",
    "消息",
    "简历",
    "搜索",
    "搜索职位、公司",
    "登录",
    "注册",
    "登录/注册",
    "上传简历",
    "立即沟通",
    "感兴趣",
    "感兴趣 立即沟通",
    "举报",
    "微信扫码分享",
    "收藏",
    "转发",
    "查看地图",
    "公司地址点击查看地图",
    "查看更多",
    "点击查看",
    "全部职位",
    "在招职位",
    "公司信息",
    "公司基本信息",
    "工商信息",
    "公司介绍",
    "工作地址",
    "职位描述",
    "岗位描述",
    "岗位职责",
    "公司福利",
    "竞争力分析",
    "查看完整个人竞争力",
    "BOSS直聘",
    "BOSS 安全提示",
    "招聘中",
    "全职",
    "兼职",
    "实习",
    "各大行业职位任你选",
    "首次验证通过即注册BOSS直聘账号",
    "+86",
    "手机号",
    "短信验证码",
    "发送验证码",
    "更多职位看过该职位的人还看了",
    "看过该职位的人还看了",
    "精选职位",
    "城市招聘 热门职位 推荐公司 热门企业",
    "企业服务",
    "职位搜索",
    "直品公益基金会",
    "求职技巧",
    "使用与帮助",
    "协议与规则",
    "防骗指南",
    "联系BOSS直聘",
    "元",
}

_NOISE_SUBSTRINGS = (
    "京ICP备",
    "京公网安备",
    "违法和不良信息举报",
    "企业服务热线",
    "老年人直连热线",
    "人力资本服务许可证",
    "Copyright",
    "BOSS直聘APP",
    "BOSS直聘严禁用人单位",
    "北京华品博睿网络技术有限公司",
    "太阳宫中路16号院",
    "投资者关系 Investor Relations",
    "扫码下载",
    "求职防骗指南",
    "用户协议",
    "隐私政策",
    "我要招聘",
    "我要找工作",
    "下载APP",
    "分享给好友",
    "查看全部",
    "打开APP",
    "个人综合排名",
    "你在？位置 一般 良好 优秀 极好",
    "工作日 8:00",
    "休息日 8:00",
    "页面更新时间",
)

_PAGE_SKELETON_MARKERS = (
    "搜索职位、公司",
    "首次验证通过即注册BOSS直聘账号",
    "查看完整个人竞争力",
    "BOSS 安全提示",
    "看过该职位的人还看了",
    "精选职位",
    "城市招聘",
    "北京华品博睿网络技术有限公司",
    "公司基本信息",
    "防骗指南",
    "无障碍专区",
)

_SALARY_LINE_RE = re.compile(
    r"(\d+(?:\.\d+)?\s*[-~至]\s*\d+(?:\.\d+)?\s*[Kk千万](?:\s*[·•]\s*\d+\s*薪)?)"
    r"|(\d{3,6}\s*[-~至]\s*\d{3,6}\s*元\s*/?\s*月(?:\s*[·•]\s*\d+\s*薪)?)"
)

_CITY_RE = re.compile(
    r"^(北京|上海|广州|深圳|杭州|成都|武汉|南京|西安|苏州|重庆|天津|长沙|郑州|东莞|佛山|合肥|厦门|青岛|宁波|无锡|珠海|福州|济南|大连|昆明|沈阳|南昌|贵阳|南宁|石家庄|太原|哈尔滨|长春|海口|兰州|银川|西宁|拉萨|呼和浩特|乌鲁木齐)"
    r"(?:[\s·•\-/]*([\u4e00-\u9fa5]{1,8}(?:区|县|市)))?"
)

_EXP_RE = re.compile(
    r"(经验不限|在校/?应届|应届生?|1年以内|1-3年|3-5年|5-10年|10年以上|不限经验)"
)

_EDU_RE = re.compile(
    r"(博士|硕士|研究生|本科|大专|专科|中专/中技|中专|高中|初中及以下|学历不限)"
)

_SCALE_RE = re.compile(
    r"(0-20人|20-99人|100-499人|500-999人|1000-9999人|10000人以上)"
)

_STAGE_RE = re.compile(
    r"(不需要融资|未融资|天使轮|Pre-A|A轮|B轮|C轮|D轮及以上|已上市|战略投资)"
)

_ACTIVE_RE = re.compile(
    r"(刚刚活跃|今日活跃|半小时内活跃|本[周月日]内?活跃|近[一二三四五六七1-7][日天周月]活跃|[1-9]\d*(?:分钟|小时|天|周|月)前活跃|在线)"
)

_HR_LINE_RE = re.compile(
    r"^([\u4e00-\u9fa5A-Za-z·]{1,12}(?:先生|女士|小姐)?)\s*[·•｜|/\s]+\s*([^\n]{2,40})$"
)

_WELFARE_KNOWN_KEYWORDS = (
    "五险一金",
    "六险一金",
    "周末双休",
    "双休",
    "大小周",
    "带薪年假",
    "年终奖",
    "十三薪",
    "13薪",
    "14薪",
    "15薪",
    "16薪",
    "绩效奖金",
    "全勤奖",
    "餐补",
    "饭补",
    "交通补助",
    "交通补贴",
    "通讯补贴",
    "房补",
    "包吃",
    "包住",
    "定期体检",
    "员工体检",
    "年度体检",
    "节日福利",
    "零食下午茶",
    "下午茶",
    "零食",
    "团建聚餐",
    "团建活动",
    "团建",
    "加班补助",
    "补充医疗保险",
    "股票期权",
    "弹性工作",
    "不加班",
    "员工旅游",
    "生日福利",
    "生育补贴",
    "免费班车",
    "高温补贴",
    "晋升空间",
    "扁平管理",
    "五险",
)

_JD_START_MARKERS = (
    "职位描述",
    "岗位描述",
    "岗位职责",
    "工作内容",
    "职位详情",
    "职位信息",
    "职责描述",
)

_JD_END_MARKERS = (
    "竞争力分析",
    "查看完整个人竞争力",
    "个人综合排名",
    "看过该职位的人还看了",
    "更多职位",
    "相似职位",
    "精选职位",
    "公司介绍",
    "公司基本信息",
    "公司名称",
    "法定代表人",
    "工商信息",
    "工作地址",
    "公司地址点击查看地图",
    "BOSS 安全提示",
    "BOSS直聘提醒您",
    "首次验证通过即注册",
    "求职防骗指南",
    "查看地图",
    "举报该职位",
    "立即沟通",
    "公司地址",
    "公司信息",
    "全部在招职位",
    "页面更新时间",
)

_ENCRYPT_ID_RE = re.compile(r"/job_detail/([A-Za-z0-9_~\-]+)\.html")
_PAGE_UPDATED_RE = re.compile(r"页面更新时间[:：]\s*(\d{4}-\d{2}-\d{2})")

_LEGAL_SUFFIX_RE = re.compile(
    r"(?:有限(?:责任)?公司|股份有限公司|科技|电子|网络|信息|智能|数字|国际|集团|实业|贸易|文化|传媒|咨询|供应链|物联|半导体)$"
)


def dedupe_welfare_tags(tags: list[str]) -> list[str]:
    """智能去重福利标签：剔除被更长标签包含的冗余短子串（如 五险一金 已覆盖 五险）。"""
    unique: list[str] = []
    seen: set[str] = set()
    for t in tags:
        clean = str(t).strip()
        if clean and clean not in seen:
            seen.add(clean)
            unique.append(clean)
    # 剔除作为其他更长标签严格子串的项
    result: list[str] = []
    for tag in unique:
        if any(tag != other and tag in other for other in unique):
            continue
        result.append(tag)
    return result


def _is_noise_line(line: str) -> bool:
    if not line:
        return True
    if line in _NOISE_EXACT:
        return True
    if any(ns in line for ns in _NOISE_SUBSTRINGS):
        return True
    return False


def _clean_lines(raw_lines: list[str]) -> tuple[list[str], int]:
    cleaned: list[str] = []
    removed = 0
    for line in raw_lines:
        if _is_noise_line(line):
            removed += 1
            continue
        cleaned.append(line)
    return cleaned, removed


def _extract_welfare_tags(lines: list[str]) -> list[str]:
    found: list[str] = []
    for line in lines[:50]:
        if len(line) > 120:
            continue
        for kw in _WELFARE_KNOWN_KEYWORDS:
            if kw in line:
                found.append(kw)
    if not found:
        joined = " ".join(lines)
        for kw in _WELFARE_KNOWN_KEYWORDS:
            if kw in joined:
                found.append(kw)
    return dedupe_welfare_tags(found)[:16]


def _extract_jd_block(raw_lines: list[str]) -> str:
    start_idx = -1
    for i, line in enumerate(raw_lines):
        normalized = line.replace("：", "").replace(":", "").strip()
        if normalized in _JD_START_MARKERS or any(
            normalized.startswith(m) and len(normalized) <= len(m) + 6
            for m in _JD_START_MARKERS
        ):
            start_idx = i + 1
            break

    if start_idx == -1:
        for i, line in enumerate(raw_lines):
            if any(
                k in line
                for k in ("岗位职责", "任职要求", "工作职责", "职位要求", "任职资格", "我们需要你")
            ):
                start_idx = i
                break

    if start_idx == -1:
        return ""

    jd_lines: list[str] = []
    for line in raw_lines[start_idx:]:
        normalized = line.replace("：", "").replace(":", "").strip()
        if any(normalized == m or normalized.startswith(m) for m in _JD_END_MARKERS):
            break
        if _is_noise_line(line):
            continue
        if len(jd_lines) >= 2 and _ACTIVE_RE.fullmatch(line):
            continue
        jd_lines.append(line)

    cleaned = "\n".join(jd_lines).strip()
    return cleaned if len(cleaned) >= 15 else ""


def _extract_work_address(raw_lines: list[str]) -> str:
    for i, line in enumerate(raw_lines):
        norm = line.replace("：", "").replace(":", "").strip()
        if norm in ("工作地址", "上班地址", "公司地址"):
            if i + 1 < len(raw_lines):
                candidate = raw_lines[i + 1].strip()
                if 4 <= len(candidate) <= 120 and not _is_noise_line(candidate):
                    return candidate
        if line.startswith(("工作地址：", "工作地址:", "上班地址：", "上班地址:")):
            candidate = re.split(r"[:：]", line, maxsplit=1)[1].strip()
            if 4 <= len(candidate) <= 120:
                return candidate
        # 真实 BOSS 详情页常见布局：地址在「公司地址点击查看地图」/「查看地图」上一行
        if ("公司地址点击查看地图" in line or norm == "查看地图") and i > 0:
            candidate = raw_lines[i - 1].strip()
            if (
                4 <= len(candidate) <= 120
                and not _is_noise_line(candidate)
                and not re.match(r"^(经营状态|注册资金|成立日期|法定代表人|企业类型|公司名称)$", candidate)
            ):
                return candidate
    return ""


def _extract_kv_after_label(raw_lines: list[str], labels: tuple[str, ...]) -> str:
    for i, line in enumerate(raw_lines):
        norm = line.replace("：", "").replace(":", "").strip()
        if norm in labels and i + 1 < len(raw_lines):
            val = raw_lines[i + 1].strip()
            if val and not _is_noise_line(val) and len(val) <= 80:
                return val
        for lbl in labels:
            if line.startswith((f"{lbl}：", f"{lbl}:")):
                val = re.split(r"[:：]", line, maxsplit=1)[1].strip()
                if val and len(val) <= 80:
                    return val
    return ""


def _extract_company_info(
    raw_lines: list[str], jd_end_hint: int
) -> dict[str, str]:
    info: dict[str, str] = {
        "company_name": "",
        "company_scale": "",
        "company_stage": "",
        "company_industry": "",
        "company_full_name": "",
        "legal_representative": "",
        "established_date": "",
        "company_type": "",
        "operating_status": "",
        "registered_capital": "",
    }

    # 1) 规模 & 融资阶段
    for line in raw_lines:
        if not info["company_scale"]:
            ms = _SCALE_RE.search(line)
            if ms:
                info["company_scale"] = ms.group(1)
        if not info["company_stage"]:
            mt = _STAGE_RE.search(line)
            if mt:
                info["company_stage"] = mt.group(1)

    # 2) 精确工商 KV 字段
    info["company_full_name"] = _extract_kv_after_label(raw_lines, ("公司名称", "企业名称", "公司全称"))
    info["legal_representative"] = _extract_kv_after_label(raw_lines, ("法定代表人",))
    info["established_date"] = _extract_kv_after_label(raw_lines, ("成立日期",))
    info["company_type"] = _extract_kv_after_label(raw_lines, ("企业类型",))
    info["operating_status"] = _extract_kv_after_label(raw_lines, ("经营状态",))
    info["registered_capital"] = _extract_kv_after_label(raw_lines, ("注册资金", "注册资本"))

    # 3) 从「公司基本信息 / 公司信息 / 公司简介 / 工商信息」提取简称与行业
    for i, line in enumerate(raw_lines):
        norm = line.replace("：", "").replace(":", "").strip()
        if norm in ("公司基本信息", "公司信息", "公司简介", "工商信息"):
            for j in range(i + 1, min(i + 8, len(raw_lines))):
                cand = raw_lines[j].strip()
                if not cand or _is_noise_line(cand):
                    continue
                if _SCALE_RE.fullmatch(cand) or _STAGE_RE.fullmatch(cand):
                    continue
                if not info["company_name"] and (
                    _LEGAL_SUFFIX_RE.search(cand)
                    or (2 <= len(cand) <= 30 and not re.search(r"[，。；：！？]", cand))
                ):
                    info["company_name"] = cand
                    continue
                if (
                    info["company_name"]
                    and not info["company_industry"]
                    and 2 <= len(cand) <= 24
                    and not _SCALE_RE.search(cand)
                    and not _STAGE_RE.search(cand)
                    and not re.search(r"\d{4}", cand)
                    and not re.search(r"[，。；：！？]", cand)
                    and cand not in ("点击查看", "查看全部")
                ):
                    info["company_industry"] = cand
                    break

    if not info["company_name"] and info["company_full_name"]:
        info["company_name"] = info["company_full_name"]

    # 4) 兜底：若标题/薪资后紧跟「公司信息」结构
    if not info["company_name"] and jd_end_hint > 0:
        for line in raw_lines[jd_end_hint : jd_end_hint + 10]:
            if _SCALE_RE.search(line) and len(line) > 8:
                prefix = re.split(r"[\s·•｜|]+", line)[0].strip()
                if 2 <= len(prefix) <= 25 and not _STAGE_RE.search(prefix):
                    info["company_name"] = prefix
                    break

    return info


def parse_boss_page_text(raw_text: str, source_url: str = "") -> dict[str, Any]:
    """零风控解析 BOSS 直聘网页复制文本（兼容整页 Ctrl+A→Ctrl+C 与纯 JD 片段）。

    设计原则：
    - 严禁把整页导航/登录框/推荐职位/页脚噪音污染进 jd_text；
    - 自动检测未登录墙（login wall）并给出明确指引；
    - 工商信息与办公地址独立结构化返回；
    - 无法可靠识别的字段一律留空，绝不脑补。
    """
    raw_lines = [
        re.sub(r"[ \t]+", " ", r).strip()
        for r in raw_text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ").splitlines()
        if r.strip()
    ]
    skeleton_hits = sum(1 for m in _PAGE_SKELETON_MARKERS if m in raw_text)
    is_full_page = skeleton_hits >= 2
    is_login_wall = ("首次验证通过即注册" in raw_text) or (
        "短信验证码" in raw_text and "发送验证码" in raw_text
    )

    lines, noise_removed = _clean_lines(raw_lines)

    title = ""
    salary_raw = ""
    salary_line_idx = -1

    # 定位薪资行
    for i, line in enumerate(lines[:35]):
        ms = _SALARY_LINE_RE.search(line)
        if ms:
            salary_raw = (ms.group(1) or ms.group(2) or "").strip()
            salary_line_idx = i
            prefix = line[: ms.start()].strip(" ·•|-｜/")
            if 2 <= len(prefix) <= 60 and not _is_noise_line(prefix):
                title = prefix
            elif i > 0:
                prev = lines[i - 1].strip()
                if (
                    2 <= len(prev) <= 60
                    and not _is_noise_line(prev)
                    and not _CITY_RE.match(prev)
                ):
                    title = prev
            break

    # 若未登录页面薪资被字体混淆成“元”，兜底提取城市/经验行之前的职位标题
    if not title and is_full_page:
        for i, line in enumerate(lines[:15]):
            if _CITY_RE.match(line) and i > 0:
                cand = lines[i - 1].strip()
                if 2 <= len(cand) <= 60 and not _is_noise_line(cand):
                    title = cand
                break

    city = ""
    district = ""
    experience = ""
    education = ""
    search_slice = lines[: max(25, (salary_line_idx + 12) if salary_line_idx >= 0 else 25)]
    for line in search_slice:
        if not city:
            mc = _CITY_RE.match(line)
            if mc:
                city = mc.group(1)
                if mc.group(2):
                    district = mc.group(2)
        if not experience:
            me = _EXP_RE.search(line)
            if me:
                experience = me.group(1)
        if not education:
            md = _EDU_RE.search(line)
            if md:
                education = md.group(1)
        if not district and city:
            mdis = re.search(rf"{re.escape(city)}[\s·•\-/]*([\u4e00-\u9fa5]{{1,6}}(?:区|县))", line)
            if mdis:
                district = mdis.group(1)

    if not experience or not education:
        for line in lines:
            if len(line) > 36:
                continue
            if not experience:
                me = _EXP_RE.search(line)
                if me:
                    experience = me.group(1)
            if not education:
                md = _EDU_RE.search(line)
                if md:
                    education = md.group(1)

    hr_name = ""
    hr_title = ""
    hr_active_status = ""
    for line in lines[:80]:
        if not hr_active_status:
            ma = _ACTIVE_RE.search(line)
            if ma and len(line) <= 32:
                hr_active_status = ma.group(1)
        if not hr_name and len(line) <= 50:
            mh = _HR_LINE_RE.match(line)
            if mh:
                cand_name = mh.group(1).strip()
                cand_title = mh.group(2).strip()
                if any(
                    role_kw in cand_title
                    for role_kw in (
                        "HR",
                        "hr",
                        "招聘",
                        "人事",
                        "经理",
                        "主管",
                        "总监",
                        "负责人",
                        "合伙人",
                        "CEO",
                        "CTO",
                        "COO",
                        "VP",
                        "老板",
                        "创始人",
                        "专员",
                        "BP",
                    )
                ):
                    hr_name = cand_name
                    hr_title = cand_title[:64]

    welfare_tags = _extract_welfare_tags(lines)
    jd_text = _extract_jd_block(raw_lines)

    # 关键防污染规则：整页复制但未定位到 JD 正文时，严禁把导航/推荐/页脚写入 jd_text
    if not jd_text and not is_full_page and not is_login_wall and len(raw_text.strip()) >= 15:
        cleaned_body = "\n".join(lines).strip()
        if len(cleaned_body) >= 15:
            jd_text = cleaned_body

    work_address = _extract_work_address(raw_lines)
    if not district and work_address:
        mdis = re.search(r"([\u4e00-\u9fa5]{1,5}(?:区|县))", work_address)
        if mdis:
            district = mdis.group(1)

    jd_end_hint = 0
    for i, l in enumerate(raw_lines):
        if any(m in l for m in ("公司介绍", "公司基本信息", "公司信息", "工商信息")):
            jd_end_hint = i
            break
    comp_info = _extract_company_info(raw_lines, jd_end_hint)

    page_updated_at = ""
    m_upd = _PAGE_UPDATED_RE.search(raw_text)
    if m_upd:
        page_updated_at = m_upd.group(1)

    encrypt_job_id = ""
    clean_url = (source_url or "").strip()
    if clean_url:
        m_id = _ENCRYPT_ID_RE.search(clean_url)
        if m_id:
            encrypt_job_id = m_id.group(1)

    warnings: list[str] = []
    if is_login_wall and not jd_text:
        warnings.append(
            "检测到粘贴内容来自未登录的 BOSS 页面，平台隐藏了「职位描述」正文与真实薪资。"
            "已自动过滤导航/推荐/页脚噪音（不会污染 JD），请点击「打开官方页面」在已登录 Chrome 中复制，或仅框选职位描述段落粘贴。"
        )
    elif is_full_page and not jd_text:
        warnings.append(
            "未能从整页文本中定位到「职位描述」正文，已拦截噪音写入；建议直接框选网页中的岗位职责/任职要求几行粘贴。"
        )

    return {
        "title": title,
        "salary_raw": salary_raw,
        "city": city,
        "district": district,
        "experience": experience,
        "education": education,
        "welfare_tags": welfare_tags,
        "hr_name": hr_name,
        "hr_title": hr_title,
        "hr_active_status": hr_active_status,
        "work_address": work_address,
        "jd_text": jd_text,
        "company_name": comp_info["company_name"],
        "company_scale": comp_info["company_scale"],
        "company_stage": comp_info["company_stage"],
        "company_industry": comp_info["company_industry"],
        "company_full_name": comp_info["company_full_name"],
        "legal_representative": comp_info["legal_representative"],
        "established_date": comp_info["established_date"],
        "company_type": comp_info["company_type"],
        "operating_status": comp_info["operating_status"],
        "registered_capital": comp_info["registered_capital"],
        "page_updated_at": page_updated_at,
        "source_url": clean_url,
        "encrypt_job_id": encrypt_job_id,
        "is_full_page": is_full_page,
        "is_login_wall": is_login_wall,
        "noise_lines_removed": noise_removed,
        "warnings": warnings,
    }
