from __future__ import annotations

import csv
import io
import re
import zipfile
from typing import Any
from xml.etree import ElementTree as ET

from sqlalchemy.orm import Session

from app.services.job_ingest import upsert_job_from_dict

_SALARY_ANCHOR_RE = re.compile(
    r"^\s*(?:\d+(?:\.\d+)?\s*[-~至]\s*\d+(?:\.\d+)?\s*[Kk千](?:\s*[·x×]\s*\d+薪)?|"
    r"\d+\s*[-~至]\s*\d+\s*元\s*(?:/\s*(?:月|天|时|周))?|"
    r"面议)\s*$"
)
_SALARY_INLINE_RE = re.compile(
    r"(\d+(?:\.\d+)?\s*[-~至]\s*\d+(?:\.\d+)?\s*[Kk千](?:\s*[·x×]\s*\d+薪)?|"
    r"\d+\s*[-~至]\s*\d+\s*元\s*(?:/\s*(?:月|天|时|周))?)"
)

_NOISE_LINES = {
    "首页",
    "职位",
    "公司",
    "校园",
    "海归",
    "APP",
    "消息",
    "面试",
    "简历",
    "搜索",
    "搜索职位、公司",
    "立即沟通",
    "感兴趣",
    "查看完整个人竞争力",
    "登录/注册",
    "发送验证码",
    "短信验证码",
    "海外",
    "无障碍专区",
    "更多筛选",
    "清空筛选条件",
    "热门职位",
    "相关推荐",
    "下载App",
    "企业服务",
    "关于我们",
    "帮助中心",
    "联系我们",
    "意见反馈",
    "上一页",
    "下一页",
}

_NOISE_SUBSTRINGS = (
    "BOSS直聘",
    "直聘严禁用人单位",
    "首次验证通过即注册",
    "京ICP备",
    "增值电信业务经营许可证",
    "网络文化经营许可证",
    "人力资源服务许可证",
    "营业执照",
    "违法违规行为",
    "个人综合排名",
    "微信扫码",
    "点击刷新",
    "加载更多",
    "没有更多了",
)

_EDU_TOKENS = ("博士", "硕士", "本科", "大专", "中专/中技", "高中", "学历不限")
_EXP_RE = re.compile(
    r"(经验不限|在校/应届|应届生|1年以内|1-3年|3-5年|5-10年|10年以上|\d+\s*[-~至]\s*\d+\s*年)"
)
_SCALE_RE = re.compile(r"(\d+\s*-\s*\d+人|\d+人以上)")
_STAGE_TOKENS = (
    "不需要融资",
    "未融资",
    "天使轮",
    "A轮",
    "B轮",
    "C轮",
    "D轮及以上",
    "已上市",
)
_ACTIVE_RE = re.compile(
    r"(刚刚活跃|今日活跃|当前在线|在线|3日内活跃|本周活跃|本月活跃|\d+分钟前|\d+小时前|\d+天前)"
)
_CITY_LIST = (
    "北京", "上海", "广州", "深圳", "杭州", "成都", "武汉", "南京", "苏州", "西安",
    "重庆", "天津", "长沙", "郑州", "东莞", "佛山", "合肥", "青岛", "厦门", "珠海",
    "福州", "宁波", "无锡", "济南", "大连", "沈阳", "昆明", "南宁", "哈尔滨", "长春",
)

# 表头自动映射规则（Excel / CSV / TSV 跨平台表格）
_HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "title": ("title", "job_name", "position", "position_name", "岗位名称", "职位名称", "岗位", "职位", "标题"),
    "company_name": ("company", "company_name", "brand_name", "公司名称", "公司", "企业名称", "企业", "品牌"),
    "salary_raw": ("salary", "salary_raw", "salary_desc", "薪资", "薪酬", "月薪", "待遇", "薪资范围"),
    "city": ("city", "city_name", "location", "城市", "工作城市", "地点"),
    "district": ("district", "area_district", "area", "区域", "区县", "商圈", "行政区"),
    "experience": ("experience", "job_experience", "exp", "经验", "经验要求", "工作经验"),
    "education": ("education", "job_degree", "degree", "学历", "学历要求"),
    "company_scale": ("scale", "company_scale", "brand_scale_name", "规模", "公司规模", "人数"),
    "company_industry": ("industry", "company_industry", "brand_industry", "行业", "公司行业", "领域"),
    "company_stage": ("stage", "company_stage", "brand_stage_name", "融资", "融资阶段", "发展阶段"),
    "welfare_tags": ("welfare", "welfare_tags", "welfare_list", "benefits", "tags", "福利", "标签", "岗位福利", "技能标签"),
    "jd_text": ("jd", "jd_text", "job_desc", "description", "职责", "岗位职责", "岗位描述", "职位描述", "工作内容", "详情"),
    "source_url": ("url", "job_url", "source_url", "link", "链接", "岗位链接", "来源链接"),
    "hr_name": ("hr", "hr_name", "boss_name", "recruiter", "联系人", "招聘者"),
    "hr_title": ("hr_title", "boss_title", "联系人职位", "招聘者职位"),
    "hr_active_status": ("hr_active", "hr_active_status", "active_status", "活跃度", "在线状态"),
    "platform": ("platform", "source", "平台", "来源", "渠道"),
    "encrypt_job_id": ("encrypt_job_id", "job_id", "external_id", "岗位id", "职位id"),
}


def _is_noise_line(line: str) -> bool:
    s = line.strip()
    if not s:
        return True
    if s in _NOISE_LINES:
        return True
    if any(sub in s for sub in _NOISE_SUBSTRINGS):
        return True
    if re.fullmatch(r"[\d\s·•|/\\\-–—.,:;!！?？+*]+", s):
        return True
    if s in ("元", "薪", "K", "k", "发布于"):
        return True
    return False


def _clean_city_district(text: str, default_city: str = "") -> tuple[str, str]:
    s = text.strip()
    city = default_city.strip()
    district = ""
    # 例如：深圳·南山区·科技园 / 深圳 南山区 / 深圳-南山
    parts = [p.strip() for p in re.split(r"[·•\-/\s]+", s) if p.strip()]
    for idx, p in enumerate(parts):
        for c in _CITY_LIST:
            if p == c or p == f"{c}市":
                city = c
                if idx + 1 < len(parts):
                    cand = parts[idx + 1]
                    if cand.endswith(("区", "县", "镇", "新区")) or len(cand) <= 6:
                        if not _EXP_RE.search(cand) and cand not in _EDU_TOKENS:
                            district = cand
                break
        if city and district:
            break
    if not district:
        m_d = re.search(r"([一-龥]{1,5}(?:区|新区|县))", s)
        if m_d:
            district = m_d.group(1)
    return city, district


def _split_welfare_tags(text: str) -> list[str]:
    if not text:
        return []
    tokens = [
        t.strip()
        for t in re.split(r"[、，,/|·\s]+", text)
        if 2 <= len(t.strip()) <= 16
    ]
    seen: set[str] = set()
    out: list[str] = []
    for t in tokens:
        if t in _EDU_TOKENS or _EXP_RE.fullmatch(t) or t in _STAGE_TOKENS:
            continue
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out[:12]


def _extract_title_and_salary(line: str) -> tuple[str, str] | None:
    """支持同一行 '产品运营 10-15K·13薪' 或纯薪资锚点行。"""
    s = line.strip()
    if _SALARY_ANCHOR_RE.match(s):
        return "", s
    m = _SALARY_INLINE_RE.search(s)
    if m:
        before = s[: m.start()].strip(" []·•|-")
        salary = m.group(1).strip()
        if 2 <= len(before) <= 60:
            return before, salary
    return None


def parse_boss_list_page(raw_text: str, default_city: str = "") -> dict[str, Any]:
    """将 BOSS 直聘搜索结果列表页 Ctrl+A 复制文本批量拆解为结构化岗位数组。

    采用「薪资行锚点」分段，兼容换行复制与单行卡片复制两种浏览器剪贴板格式。
    """
    lines = [
        ln.strip()
        for ln in (raw_text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    ]
    cleaned = [ln for ln in lines if not _is_noise_line(ln)]
    if not cleaned:
        return {"items": [], "parsed_count": 0, "skipped_blocks": 0}

    # 找出所有薪资锚点索引：每个锚点代表一个岗位卡片的核心位置
    anchors: list[tuple[int, str, str]] = []  # (idx, inline_title, salary_raw)
    for idx, ln in enumerate(cleaned):
        hit = _extract_title_and_salary(ln)
        if hit is None:
            continue
        inline_title, salary_raw = hit
        if salary_raw == "面议" and not inline_title:
            # 面议行单独出现时要求前一行像岗位标题
            if idx == 0 or len(cleaned[idx - 1]) > 45:
                continue
        # 避免同一行重复或非薪资数字误判（如福利中写"1-2人"不会命中）
        if not inline_title and idx > 0:
            prev = cleaned[idx - 1]
            # 某些页面标题被城市/符号夹着，只排除明显是公司规模/融资/经验的行
            if _SCALE_RE.fullmatch(prev) or prev in _STAGE_TOKENS or prev in _EDU_TOKENS:
                continue
        anchors.append((idx, inline_title, salary_raw))

    if not anchors:
        return {"items": [], "parsed_count": 0, "skipped_blocks": 0}

    items: list[dict[str, Any]] = []
    skipped = 0
    seen_keys: set[tuple[str, str, str]] = set()

    for pos, (a_idx, inline_title, salary_raw) in enumerate(anchors):
        # 标题提取：优先同行前缀，否则取紧邻上一行
        title = inline_title
        block_start = a_idx + 1
        if not title and a_idx > 0:
            cand = cleaned[a_idx - 1]
            cand = re.sub(r"\s*\[[^\]]{1,16}\]\s*$", "", cand).strip()
            if 2 <= len(cand) <= 65 and not _SALARY_ANCHOR_RE.match(cand):
                title = cand
        if not title or len(title) < 2:
            skipped += 1
            continue

        # 确定本卡片主体范围：截至下一个锚点（若下一锚点无同行标题则留出 1 行给它的标题）
        if pos + 1 < len(anchors):
            next_idx, next_inline, _ = anchors[pos + 1]
            block_end = next_idx if next_inline else max(block_start, next_idx - 1)
        else:
            block_end = min(len(cleaned), a_idx + 14)

        body = cleaned[block_start:block_end]

        # 从上一行尾部的 [深圳·南山区] 提取城市兜底
        city = default_city.strip()
        district = ""
        if not inline_title and a_idx > 0:
            m_br = re.search(r"\[([^\]]{1,20})\]", cleaned[a_idx - 1])
            if m_br:
                c_hit, d_hit = _clean_city_district(m_br.group(1), city)
                city, district = c_hit or city, d_hit or district

        experience = ""
        education = ""
        company_name = ""
        company_industry = ""
        company_scale = ""
        company_stage = ""
        welfare_tags: list[str] = []
        hr_name = ""
        hr_title = ""
        hr_active_status = ""
        extra_notes: list[str] = []

        for ln in body:
            # 城市/区域
            if any(c in ln for c in _CITY_LIST) and len(ln) <= 32:
                c_hit, d_hit = _clean_city_district(ln, city)
                if c_hit:
                    city = c_hit
                if d_hit and not district:
                    district = d_hit
                # 纯地理位置行（例如 "深圳·南山区·科技园" / "深圳 南山"）直接跳过，避免误认作公司名
                if not _EXP_RE.search(ln) and not any(e in ln for e in _EDU_TOKENS):
                    loc_segs = [p.strip() for p in re.split(r"[·•\-/\s]+", ln) if p.strip()]
                    if loc_segs and any(p.rstrip("市") in _CITY_LIST for p in loc_segs[:1]):
                        if not re.search(r"(公司|有限|集团|股份|事务所|研究院|实验室|银行|医院)", ln):
                            continue

            # 经验与学历
            m_exp = _EXP_RE.search(ln)
            if m_exp and not experience:
                experience = m_exp.group(1).replace(" ", "")
            for edu in _EDU_TOKENS:
                if edu in ln and not education:
                    education = edu
                    break

            # 公司规模
            m_scale = _SCALE_RE.search(ln)
            if m_scale and not company_scale:
                company_scale = m_scale.group(1).replace(" ", "")

            # 融资阶段
            for st in _STAGE_TOKENS:
                if st in ln and not company_stage:
                    company_stage = st
                    break

            # HR 活跃度
            m_act = _ACTIVE_RE.search(ln)
            if m_act and not hr_active_status:
                hr_active_status = m_act.group(1)

            # 行业/融资/规模混合行（例如 "计算机软件·C轮·1000-9999人"）
            if ("·" in ln or "•" in ln) and (m_scale or any(st in ln for st in _STAGE_TOKENS)):
                segs = [x.strip() for x in re.split(r"[·•]", ln) if x.strip()]
                if segs and not company_industry and not _SCALE_RE.search(segs[0]) and segs[0] not in _STAGE_TOKENS:
                    company_industry = segs[0][:64]
                continue

            # HR 行（例如 "张女士·招聘经理" 或 "王先生 HRBP"）
            if not hr_name and re.search(r"(先生|女士|小姐)", ln) and len(ln) <= 28:
                parts = [p.strip() for p in re.split(r"[·•\s]+", ln) if p.strip()]
                hr_name = parts[0][:32]
                if len(parts) > 1:
                    hr_title = " ".join(parts[1:])[:64]
                continue

            # 纯条件行（例如 "1-3年 本科"）跳过不作公司名
            if (m_exp or any(e in ln for e in _EDU_TOKENS)) and len(ln) <= 24:
                continue

            # 公司名称推断：短文本、非福利长串、非纯城市、非噪音
            if (
                not company_name
                and 2 <= len(ln) <= 36
                and not ln.startswith(("...", "…"))
                and not any(ch in ln for ch in ("，", "。", "；", "！"))
                and ln not in _CITY_LIST
                and not _ACTIVE_RE.fullmatch(ln)
                and not re.search(r"(五险一金|双休|年终奖|餐补|交通补助|带薪年假)", ln)
            ):
                company_name = ln
                continue

            # 福利/技能标签行
            if (
                len(ln) <= 80
                and any(
                    kw in ln
                    for kw in (
                        "五险", "双休", "年终", "餐补", "补助", "年假", "体检",
                        "期权", "零食", "团建", "班车", "绩效", "全勤", "补充医疗",
                    )
                )
            ):
                welfare_tags.extend(_split_welfare_tags(ln))
                continue

            if len(ln) >= 3 and not _ACTIVE_RE.fullmatch(ln):
                extra_notes.append(ln)

        # 去重福利标签
        dedup_welfare: list[str] = []
        for t in welfare_tags:
            if t not in dedup_welfare:
                dedup_welfare.append(t)

        # 清理误将标题带有的城市括号
        title_clean = re.sub(r"\s*\[[^\]]{1,20}\]\s*$", "", title).strip()
        if not company_name:
            company_name = "待核实公司"

        key = (title_clean, company_name, salary_raw)
        if key in seen_keys:
            skipped += 1
            continue
        seen_keys.add(key)

        snippet = "\n".join(extra_notes[:6]).strip()
        items.append(
            {
                "title": title_clean,
                "company_name": company_name,
                "salary_raw": salary_raw,
                "city": city,
                "district": district,
                "experience": experience,
                "education": education,
                "company_scale": company_scale,
                "company_industry": company_industry,
                "company_stage": company_stage,
                "welfare_tags": dedup_welfare[:12],
                "hr_name": hr_name,
                "hr_title": hr_title,
                "hr_active_status": hr_active_status,
                "jd_text": snippet,
                "source_tag": "boss_list_paste",
            }
        )

    return {
        "items": items,
        "parsed_count": len(items),
        "skipped_blocks": skipped,
    }


def _col_letters_to_index(cell_ref: str) -> int:
    m = re.match(r"^([A-Za-z]+)", cell_ref or "")
    if not m:
        return 0
    idx = 0
    for ch in m.group(1).upper():
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(0, idx - 1)


def _read_xlsx_rows(content: bytes) -> list[list[str]]:
    """纯标准库解析 .xlsx 首个工作表，支持 sharedStrings、inlineStr 与稀疏单元格。"""
    ns_main = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    rows: list[list[str]] = []
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        names = set(zf.namelist())
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in names:
            sst_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sst_root.findall(f"{ns_main}si"):
                parts = [t.text or "" for t in si.iter(f"{ns_main}t")]
                shared_strings.append("".join(parts))

        # 定位第一个工作表
        sheet_candidates = sorted(
            n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
        )
        if not sheet_candidates:
            raise ValueError("Excel 文件中未找到工作表（xl/worksheets/sheet*.xml）")
        sheet_root = ET.fromstring(zf.read(sheet_candidates[0]))

        for row_el in sheet_root.iter(f"{ns_main}row"):
            row_map: dict[int, str] = {}
            max_col = -1
            for c_el in row_el.findall(f"{ns_main}c"):
                ref = c_el.attrib.get("r", "")
                col_idx = _col_letters_to_index(ref) if ref else (max_col + 1)
                c_type = c_el.attrib.get("t", "")
                val = ""
                if c_type == "s":
                    v_el = c_el.find(f"{ns_main}v")
                    if v_el is not None and v_el.text is not None:
                        try:
                            s_idx = int(v_el.text)
                            val = shared_strings[s_idx] if 0 <= s_idx < len(shared_strings) else ""
                        except ValueError:
                            val = v_el.text
                elif c_type == "inlineStr":
                    is_el = c_el.find(f"{ns_main}is")
                    if is_el is not None:
                        val = "".join(t.text or "" for t in is_el.iter(f"{ns_main}t"))
                else:
                    v_el = c_el.find(f"{ns_main}v")
                    if v_el is not None and v_el.text is not None:
                        val = v_el.text
                row_map[col_idx] = val.strip()
                if col_idx > max_col:
                    max_col = col_idx
            if max_col >= 0:
                row_vals = [row_map.get(i, "") for i in range(max_col + 1)]
                if any(v for v in row_vals):
                    rows.append(row_vals)
    return rows


def _read_csv_rows(content: bytes, delimiter: str = ",") -> list[list[str]]:
    text = ""
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            text = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if not text:
        text = content.decode("utf-8", errors="ignore")
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    return [[cell.strip() for cell in row] for row in reader if any(c.strip() for c in row)]


def _map_header_field(header: str) -> str | None:
    clean = re.sub(r"[\s_\-*（）()]+", "", header or "").lower()
    if not clean:
        return None
    for field, aliases in _HEADER_ALIASES.items():
        for alias in aliases:
            a_clean = re.sub(r"[\s_\-*（）()]+", "", alias).lower()
            if clean == a_clean:
                return field
    for field, aliases in _HEADER_ALIASES.items():
        for alias in aliases:
            a_clean = re.sub(r"[\s_\-*（）()]+", "", alias).lower()
            if a_clean and a_clean in clean and len(a_clean) >= 2:
                return field
    return None


def parse_spreadsheet_jobs(
    filename: str,
    content: bytes,
    default_city: str = "",
    default_platform: str = "manual_table",
) -> dict[str, Any]:
    """解析 .csv / .tsv / .xlsx 多渠道岗位表格为标准字典列表。"""
    ext = (filename or "").lower().rsplit(".", 1)[-1] if "." in (filename or "") else ""
    if ext == "xlsx":
        rows = _read_xlsx_rows(content)
    elif ext == "tsv":
        rows = _read_csv_rows(content, delimiter="\t")
    elif ext in ("csv", "txt"):
        rows = _read_csv_rows(content, delimiter=",")
    else:
        raise ValueError("仅支持 .xlsx、.csv、.tsv 格式的岗位表格文件")

    if len(rows) < 2:
        return {"items": [], "headers": rows[0] if rows else [], "mapped_fields": {}, "skipped_rows": 0}

    headers = rows[0]
    col_map: dict[int, str] = {}
    used_fields: set[str] = set()
    for idx, h in enumerate(headers):
        mapped = _map_header_field(h)
        if mapped and mapped not in used_fields:
            col_map[idx] = mapped
            used_fields.add(mapped)

    if "title" not in used_fields:
        raise ValueError("未能识别「岗位名称/职位/title」列，请下载标准模板表头后重试")

    items: list[dict[str, Any]] = []
    skipped = 0
    for r in rows[1:]:
        record: dict[str, Any] = {}
        for idx, field in col_map.items():
            if idx < len(r) and r[idx] != "":
                record[field] = r[idx]
        title = str(record.get("title") or "").strip()
        if not title:
            skipped += 1
            continue
        if default_city and not record.get("city"):
            record["city"] = default_city.strip()
        if not record.get("platform"):
            record["platform"] = default_platform
        # 支持中文别名平台标准化
        plat_raw = str(record.get("platform") or "").lower()
        if any(k in plat_raw for k in ("boss", "直聘", "zhipin")):
            record["platform"] = "zhipin"
        elif any(k in plat_raw for k in ("猎聘", "liepin")):
            record["platform"] = "liepin"
        elif any(k in plat_raw for k in ("智联", "zhaopin")):
            record["platform"] = "zhaopin"
        elif any(k in plat_raw for k in ("前程", "51job")):
            record["platform"] = "51job"
        elif any(k in plat_raw for k in ("拉勾", "lagou")):
            record["platform"] = "lagou"
        elif any(k in plat_raw for k in ("实习僧", "shixiseng")):
            record["platform"] = "shixiseng"
        else:
            record["platform"] = plat_raw[:32] or default_platform

        items.append(record)

    return {
        "items": items,
        "headers": headers,
        "mapped_fields": {headers[i]: f for i, f in col_map.items()},
        "skipped_rows": skipped,
    }


def ingest_batch_job_dicts(
    db: Session,
    jobs: list[dict[str, Any]],
    default_platform: str = "zhipin",
) -> dict[str, Any]:
    """统一批量入库，自动去重、关联公司、触发当前画像硬排雷。"""
    new_count = 0
    updated_count = 0
    skipped_count = 0
    errors: list[str] = []
    job_ids: list[int] = []

    for idx, raw in enumerate(jobs):
        if not isinstance(raw, dict):
            skipped_count += 1
            continue
        plat = str(raw.get("platform") or default_platform).strip() or default_platform
        try:
            job, is_new = upsert_job_from_dict(db, raw, platform=plat)
            job_ids.append(job.id)
            if is_new:
                new_count += 1
            else:
                updated_count += 1
        except ValueError as exc:
            skipped_count += 1
            if len(errors) < 10:
                errors.append(f"第 {idx + 1} 条跳过：{exc}")

    db.commit()
    return {
        "total": len(jobs),
        "new_count": new_count,
        "updated_count": updated_count,
        "skipped_count": skipped_count,
        "job_ids": job_ids[:50],
        "errors": errors,
    }


def build_csv_template_bytes() -> bytes:
    """生成带 UTF-8 BOM 的标准跨平台岗位导入模板（Excel 双击不乱码）。"""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "岗位名称",
            "公司名称",
            "薪资",
            "城市",
            "区域",
            "经验",
            "学历",
            "公司规模",
            "公司行业",
            "融资阶段",
            "福利标签",
            "岗位职责",
            "岗位链接",
            "平台",
        ]
    )
    writer.writerow(
        [
            "AI解决方案产品运营（示例）",
            "示例科技有限公司",
            "12-18K·13薪",
            "深圳",
            "南山区",
            "经验不限",
            "本科",
            "100-499人",
            "人工智能",
            "B轮",
            "双休、五险一金、定期体检",
            "负责AI知识库与B端方案梳理、推进跨部门项目落地与复盘。",
            "https://example.com/job/demo",
            "zhipin",
        ]
    )
    return ("\ufeff" + buf.getvalue()).encode("utf-8")
