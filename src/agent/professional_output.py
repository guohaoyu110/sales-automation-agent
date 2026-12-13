"""
专业业务输出生成器
生成类似正规公司的专业报价单、工单、审批单（Markdown格式，Streamlit直接渲染）
"""

from datetime import datetime, timedelta
from typing import Dict, Any, List
from src.agent.state import AgentState, VehicleParams, RouteDecision


TIER_DISPLAY = {"new": "新客户", "regular": "老客户", "vip": "VIP客户"}
STOCK_DISPLAY = {"in_stock": "✅ 现货", "low_stock": "⚠️ 库存紧张", "out_of_stock": "❌ 需调货"}
SHIPPING_DISPLAY = {"pending": "待发货", "in_transit": "🚚 运输中", "delivered": "✅ 已签收", "returned": "已退回"}
PART_TYPE_DISPLAY = {
    "body_panels": "车身面板", "exhaust": "排气系统", "brake": "刹车改装套件",
    "suspension": "4寸升高悬挂套件", "radiator": "散热器",
}

# 技师复核清单（按零件类别）
TECH_CHECKLIST = {
    "radiator": [
        "进出水口位置和管径是否与换装后的发动机匹配",
        "散热器芯体尺寸是否适配原车安装位和风扇护罩",
        "散热容量是否满足换装发动机（如V8）的散热需求",
        "是否需要定制支架、转接水管或电子风扇",
    ],
    "exhaust": [
        "排气歧管/头段接口是否与换装发动机匹配",
        "排气管走向是否与底盘、传动轴干涉",
        "是否需要定制转接段或吊耳",
    ],
}
DEFAULT_CHECKLIST = [
    "零件安装接口与改装后车辆是否匹配",
    "是否与其他改装部件存在空间干涉",
    "是否需要定制转接件或额外配件",
]


def _money(value: float) -> str:
    return f"${value:,.2f}"


class ProfessionalOutputGenerator:
    """专业业务输出生成器"""
    
    def __init__(self):
        self.company_name = "RESTOMOD汽车改装零件有限公司"
        self.company_address = "上海市浦东新区张江高科技园区 创新路888号"
        self.company_phone = "+86 21 8888 8888"
        self.company_email = "sales@restomod-parts.com"
        self.company_website = "www.restomod-parts.com"
    
    # ------------------------------------------------------------------ 公共片段
    def _vehicle_text(self, params: VehicleParams) -> str:
        parts = [params.make.upper(), params.model.upper().replace("_", " ")]
        if params.year and params.year != 2000:
            parts.append(str(params.year))
        if params.engine:
            parts.append(f"（{params.engine}）")
        return " ".join(parts)
    
    def _customer_section(self, customer: Dict[str, Any]) -> str:
        tier = customer.get("tier", "new")
        return (
            "### 客户信息\n"
            f"- **客户名称**: {customer.get('name', '新客户')}\n"
            f"- **客户编号**: {customer.get('account_id') or '新客户（未建档）'}\n"
            f"- **客户等级**: {TIER_DISPLAY.get(tier, tier)}\n"
        )
    
    def _footer(self) -> str:
        return (
            "---\n\n"
            "### 付款与服务条款\n"
            "1. **付款方式**: 电汇/TT，货币为美元(USD)\n"
            "2. **付款期限**: 确认订单后30天内\n"
            "3. **质保**: 12个月质量保证，提供安装技术支持\n"
            "4. **说明**: 价格不含关税和本地税费\n\n"
            "### 联系方式\n"
            f"**{self.company_name}**  \n"
            f"📍 {self.company_address}  \n"
            f"📞 {self.company_phone} ｜ 📧 {self.company_email} ｜ 🌐 {self.company_website}\n\n"
            "**销售代表**: 张经理 ｜ **技术支持**: 李工程师\n\n"
            "---\n"
            "*本报价单由RESTOMOD销售自动化系统生成，如有疑问请联系销售团队。*\n"
        )
    
    # ------------------------------------------------------------------ 报价单（场景1/5/6）
    def generate_quote(self, state: AgentState) -> str:
        """生成正式报价单：标准报价、多SKU报价（含安装前置条件）、老客户复购报价"""
        params = state["extracted_params"]
        customer = state.get("customer_history") or {"tier": "new", "name": "新客户"}
        price = state.get("price_calculation") or {}
        stock = state.get("inventory_status") or {}
        items = state.get("line_items") or []
        prerequisites = state.get("installation_prerequisites") or []
        repurchase = state.get("is_repurchase", False)
        
        now = datetime.now()
        prefix = "RQ" if repurchase else "QT"
        title = "快速复购报价单" if repurchase else "正式报价单"
        
        sections = [
            f"# 🚗 {self.company_name}\n## {title}\n\n"
            f"**报价单号**: {prefix}-{now.strftime('%Y%m%d%H%M')}  \n"
            f"**报价日期**: {now.strftime('%Y年%m月%d日')}  \n"
            f"**有效期至**: {(now + timedelta(days=30)).strftime('%Y年%m月%d日')}\n\n---\n",
            self._customer_section(customer),
        ]
        
        if repurchase:
            sections.append(self._history_section(customer))
        else:
            part_names = "、".join(PART_TYPE_DISPLAY.get(p, p) for p in (state.get("part_types") or [params.part_type]))
            sections.append(
                "### 询盘摘要\n"
                f"- **车辆**: {self._vehicle_text(params)}\n"
                f"- **需求零件**: {part_names}\n"
                f"- **需求数量**: 每项 {params.quantity} 套\n"
            )
        
        sections.append(self._line_items_section(items))
        
        if prerequisites:
            sections.append(self._prerequisites_section(prerequisites, items))
        
        optional = [i for i in items if i.get("optional") and i.get("priced")]
        if optional:
            rows = "".join(
                f"| {i['part_number']} | {i['description']} | {_money(i['unit_price'])} | {i['reason']} |\n"
                for i in optional
            )
            sections.append(
                "### 可选推荐配件（未计入报价总额）\n"
                "| 零件编号 | 描述 | 单价 | 推荐理由 |\n|---|---|---|---|\n" + rows
            )
        
        sections.append(self._price_summary_section(price))
        
        lead_time = stock.get("lead_time_days", 0)
        sections.append(
            "### 库存与交货\n"
            f"- **库存状态**: {stock.get('status_display', '未知')}\n"
            f"- **预计发货**: 确认订单后 {lead_time} 个工作日内\n"
            "- **运输方式**: 标准陆运（含保险）\n"
        )
        
        sections.append(self._footer())
        return "\n".join(sections)
    
    def _history_section(self, customer: Dict[str, Any]) -> str:
        summary = customer.get("order_summary") or {}
        latest = customer.get("latest_order") or {}
        text = (
            "### 历史采购摘要\n"
            f"- **建档日期**: {customer.get('join_date', '-')}\n"
            f"- **累计订单**: {customer.get('order_count') or summary.get('total_orders', 0)} 笔\n"
            f"- **累计消费**: {_money(customer.get('total_spent', 0.0))}\n"
            f"- **最近下单**: {latest.get('date', '-')}\n\n"
        )
        if latest:
            delivered = latest.get("actual_delivery")
            text += (
                "### 上一单物流状态\n"
                "| 项目 | 信息 |\n|---|---|\n"
                f"| 订单号 | {latest.get('order_id', '-')} |\n"
                f"| 承运商 | {latest.get('carrier') or '-'} |\n"
                f"| 物流单号 | **{latest.get('tracking_number') or '-'}** |\n"
                f"| 运输状态 | {SHIPPING_DISPLAY.get(latest.get('shipping_status'), latest.get('shipping_status', '-'))} |\n"
                f"| {'实际送达' if delivered else '预计送达'} | {delivered or latest.get('estimated_delivery', '-')} |\n\n"
                "*本次复购按上一单的SKU和数量报价，客户确认后即可下单。*\n"
            )
        return text
    
    def _line_items_section(self, items: List[Dict[str, Any]]) -> str:
        billable = [i for i in items if not i.get("optional")]
        if not billable:
            return "### 报价明细\n暂无可报价的零件。\n"
        rows = ""
        for n, item in enumerate(billable, 1):
            if not item.get("priced"):
                rows += f"| {n} | {item['part_number']} | {item.get('description', '')} | - | {item['quantity']} | - | - |\n"
                continue
            label = item["description"]
            if item.get("source") == "必买关联配件":
                label = f"🔗 {label}（必买关联配件）"
            rows += (
                f"| {n} | {item['part_number']} | {label} | {_money(item['base_price'])} | "
                f"{item['quantity']} | {_money(item['final_total'])} | {STOCK_DISPLAY.get(item['stock_status'], '-')} |\n"
            )
        return (
            "### 报价明细\n"
            "| # | 零件编号 | 描述 | 标准单价 | 数量 | 折后小计 | 库存 |\n"
            "|---|---|---|---|---|---|---|\n" + rows
        )
    
    def _prerequisites_section(self, prerequisites: List[str], items: List[Dict[str, Any]]) -> str:
        # 规则库中以"建议"开头的是推荐项，其余是硬性前置条件
        hard = [p for p in prerequisites if not p.startswith("建议")]
        soft = [p for p in prerequisites if p.startswith("建议")]
        lines = "".join(f"- ⚠️ **{p}**\n" for p in hard)
        if soft:
            lines += "\n**建议项**:\n" + "".join(f"- {p}\n" for p in soft)
        required = [i for i in items if i.get("source") == "必买关联配件"]
        added = ""
        if required:
            added = "\n**已自动加入报价的必买配件**:\n" + "".join(
                f"- {i['part_number']} {i.get('description', '')}：{i.get('reason', '')}\n" for i in required
            )
        return (
            "### ⚠️ 安装前置条件（请务必阅读）\n"
            "以下条件来自安装规则库，不满足将导致无法安装或存在安全隐患：\n\n"
            + lines + added
        )
    
    def _price_summary_section(self, price: Dict[str, Any]) -> str:
        if not price:
            return "### 价格汇总\n价格信息暂不可用，请联系销售代表。\n"
        tier = price.get("loyalty_tier", "new")
        multiplier = price.get("loyalty_multiplier", 1.0)
        rows = f"| 标准价合计 | {_money(price.get('original_price', 0.0))} |\n"
        if price.get("bulk_discount_applied"):
            rows += f"| 批量折扣 | -{price.get('bulk_discount_rate', 0.0):.0%}（数量超过10套） |\n"
        else:
            rows += "| 批量折扣 | 未达到批量条件（超过10套享10%） |\n"
        if multiplier < 1.0:
            rows += f"| 客户等级价 | {TIER_DISPLAY.get(tier, tier)} ×{multiplier:.2f} |\n"
        if price.get("requested_discount") and price.get("final_price") == price.get("customer_expected_price"):
            rows += f"| 额外折扣（权限内） | -{price['requested_discount']:.0%} |\n"
        rows += f"| 总折扣率 | {price.get('total_discount_rate', 0.0):.1%} |\n"
        rows += f"| **报价总额(USD)** | **{_money(price.get('final_price', 0.0))}** |\n"
        return "### 价格汇总\n| 项目 | 金额 |\n|---|---|\n" + rows
    
    # ------------------------------------------------------------------ 追问话术（场景2）
    def generate_follow_up(self, missing_fields: List[str], params: VehicleParams) -> str:
        """生成专业追问话术"""
        current_date = datetime.now().strftime("%Y年%m月%d日 %H:%M")
        inquiry_id = f"INQ-{datetime.now().strftime('%Y%m%d%H%M')}"
        
        field_info = {
            "车辆品牌": {"question": "车辆品牌", "examples": "Toyota, Ford, Jeep等", "importance": "必需"},
            "车辆型号": {"question": "车辆具体型号", "examples": "FJ40, Mustang, Wrangler等", "importance": "必需"},
            "零件类型": {"question": "所需零件类型", "examples": "车身面板、排气系统等", "importance": "必需"},
            "发动机型号": {"question": "发动机型号", "examples": "2.3T EcoBoost, 5.0L V8等", "importance": "重要"},
            "客户编号": {"question": "正确的客户编号", "examples": "B204（见历史订单或发票）", "importance": "必需"},
        }
        
        missing_list = [field_info[field] for field in missing_fields if field in field_info]
        if not missing_list:
            return "请提供更详细的车辆信息。"
        
        table_rows = ""
        for i, info in enumerate(missing_list, 1):
            table_rows += f"| {i} | **{info['question']}** | {info['importance']} | {info['examples']} |\n"
        
        return f"""# 🚗 {self.company_name}
## 询盘信息补充请求

**询盘编号**: {inquiry_id}  
**提交时间**: {current_date}  

---

### 尊敬的客户您好！

感谢您的询盘。为提供准确报价，我们需要以下信息：

### 缺失信息清单
| 序号 | 需要的信息 | 重要性 | 示例 |
|------|------------|--------|------|
{table_rows}
### 请通过以下方式补充：
1. 直接回复本消息
2. 邮件至: {self.company_email}
3. 电话: {self.company_phone}

---
*完整信息确保准确匹配，感谢配合！*
"""
    
    # ------------------------------------------------------------------ 技师复核工单（场景4）
    def generate_tech_review(self, state: AgentState) -> str:
        """生成技师复核工单：打包车辆背景和改装描述，不给出自动兼容性承诺"""
        params = state["extracted_params"]
        now = datetime.now()
        confidence = state.get("confidence_score", 0.0)
        results = state.get("knowledge_results") or []
        customer = state.get("customer_history") or {}
        
        # 改装情况
        mod_lines = []
        for r in results:
            check = r.get("non_standard_check") or {}
            keywords = check.get("detected_keywords") or []
            if keywords:
                mod_lines.append(f"- 询盘中检测到非标改装信息：{', '.join(keywords)}")
            known = check.get("known_mod_info")
            if known:
                mod_lines.append(
                    f"- 知识库记录：{known.get('notes', '')}（原厂发动机 {known.get('original_engine', '-')}，"
                    f"常见换装 {', '.join(known.get('common_swaps', []))}）"
                )
            if r.get("engine_note"):
                mod_lines.append(f"- {r['engine_note']}")
        if params.engine:
            mod_lines.insert(0, f"- 发动机：**{params.engine}**")
        mod_lines = list(dict.fromkeys(mod_lines)) or ["- 未识别到具体改装描述，请技师与客户确认车辆改装清单"]
        
        # 系统查询结果
        result_rows = "".join(
            f"| {PART_TYPE_DISPLAY.get(r['part_type'], r['part_type'])} | "
            f"{r['part_number'] or '无匹配记录'} | {r['confidence']:.0%} | {r.get('suggestion', '')} |\n"
            for r in results
        ) or f"| {params.part_type} | 无匹配记录 | {confidence:.0%} | 知识库无该车型记录 |\n"
        
        part_types = state.get("part_types") or [params.part_type]
        checklist = []
        for part_type in part_types:
            checklist.extend(TECH_CHECKLIST.get(part_type, DEFAULT_CHECKLIST))
        checklist_text = "".join(f"{n}. {item}\n" for n, item in enumerate(dict.fromkeys(checklist), 1))
        part_names = "、".join(PART_TYPE_DISPLAY.get(p, p) for p in part_types)
        
        return f"""# 🚗 {self.company_name}
## 技师复核工单

**工单编号**: TR-{now.strftime('%Y%m%d%H%M')}  
**创建时间**: {now.strftime('%Y年%m月%d日 %H:%M')}  
**优先级**: 高（客户等待答复）  
**指派给**: 资深技师组（王技师）

---

> ⚠️ **系统未作出兼容性承诺**：知识库中没有该改装车辆的明确兼容记录，匹配置信度 **{confidence:.0%}**，低于 70% 阈值。技师确认前，**不得向客户承诺"可直接无损安装"**。

### 车辆背景
| 项目 | 信息 |
|---|---|
| 车辆 | {self._vehicle_text(params)} |
| 年份 | {params.year if params.year != 2000 else '未提供'} |
| 发动机 | {params.engine or '未提供'} |
| 客户 | {customer.get('name', '新客户')} |

### 改装情况
{chr(10).join(mod_lines)}

### 客户需求
- **需求零件**: {part_names} × {params.quantity}
- **客户原话**: "{state.get('inquiry_text', '')}"

### 系统查询结果
| 零件类别 | 匹配零件 | 置信度 | 系统建议 |
|---|---|---|---|
{result_rows}
### 请技师确认
{checklist_text}
### 处理时限
1. 技师接单：1小时内
2. 复核结论（可装 / 需配件 / 需定制 / 不可装）：4小时内
3. 销售根据结论回复客户并报价

### 给客户的临时回复（可直接发送）
> 您好，您的车辆做过发动机换装，属于非标改装。为避免装配问题，我们已安排资深技师复核，将在4小时内确认能否安装以及是否需要额外配件，届时给您正式报价。
"""
    
    # ------------------------------------------------------------------ 销售经理审批单（场景3）
    def generate_human_approval(self, state: AgentState) -> str:
        """生成超权限折扣审批单：展示系统建议价与客户期望价的差额"""
        params = state["extracted_params"]
        price = state.get("price_calculation") or {}
        customer = state.get("customer_history") or {}
        now = datetime.now()
        
        original = price.get("original_price", 0.0)
        system_price = price.get("system_price", price.get("final_price", 0.0))
        system_rate = (1 - system_price / original) if original else 0.0
        redline = price.get("margin_redline", 0.15)
        requested = price.get("requested_discount", 0.0)
        expected = price.get("customer_expected_price", system_price)
        effective = price.get("requested_total_discount_rate", system_rate)
        gap = price.get("price_gap", 0.0)
        redline_price = original * (1 - redline)
        
        rows = (
            f"| 标准价合计 | {_money(original)} | 0.0% |\n"
            f"| 系统建议价（{'批量价' if price.get('bulk_discount_applied') else '标准价'}） | {_money(system_price)} | {system_rate:.1%} |\n"
        )
        if requested:
            rows += f"| 客户期望价（再降{requested:.0%}） | **{_money(expected)}** | **{effective:.1%}** |\n"
            rows += f"| **差额（建议价 − 期望价）** | **{_money(gap)}** | |\n"
        rows += f"| 红线内最低可报价 | {_money(redline_price)} | {redline:.0%} |\n"
        
        part_names = "、".join(PART_TYPE_DISPLAY.get(p, p) for p in (state.get("part_types") or [params.part_type]))
        
        return f"""# 🚗 {self.company_name}
## 销售经理审批单 · 折扣超权限

**申请单号**: APP-{now.strftime('%Y%m%d%H%M')}  
**申请时间**: {now.strftime('%Y年%m月%d日 %H:%M')}  
**审批人**: 销售经理  

---

> 🔴 **触发毛利红线，已转销售经理审批**：总折扣 **{effective:.1%}** 超过 {redline:.0%} 毛利安全线 {effective - redline:.1%}，超出销售权限。

### 订单信息
- **客户**: {customer.get('name', '新客户')}（{TIER_DISPLAY.get(customer.get('tier', 'new'), '新客户')}）
- **车辆**: {self._vehicle_text(params)}
- **零件**: {part_names} × {params.quantity} 套
- **客户诉求**: "{state.get('inquiry_text', '')}"

### 价格对比
| 项目 | 金额(USD) | 总折扣率 |
|---|---|---|
{rows}
### 审批选项
1. **批准客户期望价** {_money(expected)}（毛利低于红线，需说明原因）
2. **按红线价还价** {_money(redline_price)}（总折扣 {redline:.0%}，在安全线内）
3. **维持系统建议价** {_money(system_price)}

### 处理时限
4个工作小时内完成审批，审批前不向客户确认最终价格。

---
*所有审批遵循公司财务政策。*
"""


# 全局实例
professional_output = ProfessionalOutputGenerator()
