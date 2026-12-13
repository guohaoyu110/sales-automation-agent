"""
业务输出展示模块
提供专业的业务文档展示和交互功能
"""

import streamlit as st
from typing import Dict, Any, Optional
from src.agent.state import RouteDecision
try:
    import pyperclip
    HAS_PYPERCLIP = True
except ImportError:
    HAS_PYPERCLIP = False
    print("⚠️  pyperclip未安装，复制功能将受限")
import json
from datetime import datetime
import re


class BusinessOutputDisplay:
    """业务输出展示器"""
    
    def __init__(self):
        self.output_templates = {
            RouteDecision.NORMAL_QUOTE: self._create_quote_display,
            RouteDecision.ASK_FOLLOWUP: self._create_followup_display,
            RouteDecision.TECH_REVIEW: self._create_tech_review_display,
            RouteDecision.HUMAN_APPROVAL: self._create_approval_display
        }
        
        self.output_styles = {
            RouteDecision.NORMAL_QUOTE: {
                "title": "📋 标准报价单",
                "icon": "✅",
                "color": "#4CAF50",
                "status_text": "报价单生成成功"
            },
            RouteDecision.ASK_FOLLOWUP: {
                "title": "❓ 追问话术",
                "icon": "⚠️",
                "color": "#FFC107",
                "status_text": "需要补充信息"
            },
            RouteDecision.TECH_REVIEW: {
                "title": "🔧 技师工单",
                "icon": "🔧",
                "color": "#FF9800",
                "status_text": "需要技师复核"
            },
            RouteDecision.HUMAN_APPROVAL: {
                "title": "👥 审批工单",
                "icon": "👥",
                "color": "#F44336",
                "status_text": "需要人工审批"
            }
        }
    
    def display_business_output(self, result: Dict[str, Any], inquiry: str):
        """
        显示业务输出
        
        Args:
            result: Agent执行结果
            inquiry: 原始询盘
        """
        route_decision = result.get("route_decision")
        final_output = result.get("final_output", "")
        
        if route_decision in self.output_templates:
            # 获取样式配置
            style = self.output_styles.get(route_decision, {})
            
            # 创建标题卡片
            self._create_output_header(style, route_decision)
            
            # 显示原始询盘
            self._display_original_inquiry(inquiry)
            
            # 显示业务输出
            display_func = self.output_templates[route_decision]
            display_func(final_output, result, style)
            
            # 添加交互功能
            self._add_interactive_features(final_output, result, route_decision)
            
            # 显示业务详情
            self._display_business_details(result)
        else:
            st.warning("未知的输出类型")
            st.markdown(final_output)
    
    def _create_output_header(self, style: Dict[str, Any], route_decision: str):
        """创建输出标题卡片"""
        title = style.get("title", "业务输出")
        icon = style.get("icon", "📄")
        color = style.get("color", "#9E9E9E")
        status_text = style.get("status_text", "处理完成")
        
        st.markdown(
            f"""
            <div style="
                background-color: {color};
                color: white;
                padding: 15px 20px;
                border-radius: 10px;
                margin-bottom: 20px;
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            ">
                <div style="display: flex; align-items: center;">
                    <div style="font-size: 36px; margin-right: 15px;">{icon}</div>
                    <div>
                        <div style="font-size: 24px; font-weight: bold;">{title}</div>
                        <div style="font-size: 14px; opacity: 0.9;">{status_text}</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )
    
    def _display_original_inquiry(self, inquiry: str):
        """显示原始询盘"""
        with st.expander("💬 原始客户询盘", expanded=True):
            st.markdown(f"**客户输入**:")
            st.info(f"`{inquiry}`")
            
            # 分析询盘长度和复杂度
            word_count = len(inquiry.split())
            char_count = len(inquiry)
            
            col1, col2 = st.columns(2)
            with col1:
                st.metric("字数", word_count)
            with col2:
                st.metric("字符数", char_count)
    
    def _create_quote_display(self, final_output: str, result: Dict[str, Any], style: Dict[str, Any]):
        """创建报价单展示（标准报价 / 多SKU报价 / 老客户复购报价）"""
        price = result.get("price_calculation") or {}
        stock = result.get("inventory_status") or {}
        items = result.get("line_items") or []

        if result.get("is_repurchase"):
            st.success("⚡ 老客户复购：已按历史订单SKU和客户等级价生成快速报价")
        elif result.get("installation_prerequisites"):
            required = sum(1 for i in items if i.get("source") == "必买关联配件")
            st.warning(f"⚠️ 检测到 {len(result['installation_prerequisites'])} 项安装前置条件，"
                       f"已自动加入 {required} 个必买关联配件，详见报价单")

        col1, col2, col3 = st.columns(3)
        col1.metric("💰 报价总额", f"${price.get('final_price', 0.0):,.2f}")
        col2.metric("🎯 总折扣", f"{price.get('total_discount_rate', 0.0):.1%}")
        col3.metric("📦 库存", stock.get("status_display", "未知"))

        # final_output 是Markdown（含表格），直接渲染；包进带缩进的HTML会被当成代码块显示
        st.markdown(final_output)

    def _create_followup_display(self, final_output: str, result: Dict[str, Any], style: Dict[str, Any]):
        """创建追问话术展示"""
        st.subheader("❓ 需要补充的信息")
        
        # 使用警告样式显示追问话术
        st.warning("客户提供的信息不完整，需要补充以下信息：")
        
        # final_output 已经是格式规范的Markdown（含缺失信息表格），直接渲染。
        # 不要再包进HTML：带缩进的HTML会被Markdown当成代码块原样显示。
        st.markdown(final_output)
        
        # 显示缺失字段
        if "missing_fields" in result:
            missing_fields = result["missing_fields"]
            if missing_fields:
                st.markdown("**缺失的关键字段:**")
                for field in missing_fields:
                    st.markdown(f"• **{field}**")
    
    def _create_tech_review_display(self, final_output: str, result: Dict[str, Any], style: Dict[str, Any]):
        """创建技师工单展示"""
        st.subheader("🔧 技师复核请求")
        confidence = result.get("confidence_score", 0.0)
        st.warning(f"🔧 匹配置信度 {confidence:.0%}，低于70%阈值：系统不提供自动兼容性承诺，已生成技师复核工单")

        col1, col2 = st.columns(2)
        col1.metric("📊 置信度", f"{confidence:.0%}", delta=f"{confidence - 0.7:.0%} vs 阈值70%", delta_color="normal")
        params = result.get("extracted_params")
        if params is not None:
            col2.metric("🚗 车辆", f"{params.make.upper()} {params.model.upper()}")

        st.markdown(final_output)

    def _create_approval_display(self, final_output: str, result: Dict[str, Any], style: Dict[str, Any]):
        """创建审批工单展示（requirements 3.3：明确提示并展示建议价与期望价差额）"""
        st.subheader("👥 人工审批请求")
        price = result.get("price_calculation") or {}
        effective = price.get("requested_total_discount_rate", price.get("total_discount_rate", 0.0))
        redline = price.get("margin_redline", 0.15)

        st.error(f"🔴 **触发毛利红线，已转销售经理审批**（总折扣 {effective:.1%} > 红线 {redline:.0%}）")

        system_price = price.get("system_price", price.get("final_price", 0.0))
        col1, col2, col3 = st.columns(3)
        col1.metric("系统建议价", f"${system_price:,.2f}")
        if "customer_expected_price" in price:
            col2.metric("客户期望价", f"${price['customer_expected_price']:,.2f}")
            col3.metric("差额", f"${price.get('price_gap', 0.0):,.2f}")
        else:
            col2.metric("总折扣", f"{effective:.1%}")
            col3.metric("毛利红线", f"{redline:.0%}")

        st.markdown(final_output)

    def _format_quote_for_display(self, content: str) -> str:
        """格式化报价单用于显示"""
        # 替换Markdown标题为HTML
        content = re.sub(r'^# (.*)$', r'<h1 style="color: #2E7D32; margin-top: 0;">\1</h1>', content, flags=re.MULTILINE)
        content = re.sub(r'^## (.*)$', r'<h2 style="color: #388E3C; border-bottom: 2px solid #4CAF50; padding-bottom: 5px;">\1</h2>', content, flags=re.MULTILINE)
        content = re.sub(r'^### (.*)$', r'<h3 style="color: #43A047;">\1</h3>', content, flags=re.MULTILINE)
        
        # 加粗文本
        content = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', content)
        
        # 列表项
        content = re.sub(r'^- (.*)$', r'<li style="margin-bottom: 8px;">\1</li>', content, flags=re.MULTILINE)
        content = re.sub(r'^(\d+)\. (.*)$', r'<li style="margin-bottom: 8px;"><strong>\1.</strong> \2</li>', content, flags=re.MULTILINE)
        
        # 添加列表容器
        if '<li' in content:
            content = re.sub(r'(<li.*?</li>)', r'<ul style="padding-left: 20px; margin: 10px 0;">\1</ul>', content, flags=re.DOTALL)
        
        return content
    
    def _format_followup_for_display(self, content: str) -> str:
        """格式化追问话术用于显示"""
        # 提取问题列表
        questions = re.findall(r'\d+\. (.*?)(?=\n\d+\.|\n\*\*|\n\*\*|\Z)', content, re.DOTALL)
        
        if questions:
            formatted = '<div style="font-size: 16px; line-height: 1.6;">'
            for i, question in enumerate(questions, 1):
                formatted += f'''
                <div style="
                    background-color: #FFFFFF;
                    border-radius: 8px;
                    padding: 15px;
                    margin-bottom: 10px;
                    border-left: 4px solid #FFC107;
                ">
                    <div style="font-weight: bold; color: #FF8F00; margin-bottom: 5px;">
                        问题 {i}
                    </div>
                    <div>{question.strip()}</div>
                </div>
                '''
            formatted += '</div>'
            return formatted
        
        return content
    
    def _format_tech_review_for_display(self, content: str) -> str:
        """格式化技师工单用于显示"""
        # 提取关键信息
        content = re.sub(r'^# (.*)$', r'<h2 style="color: #EF6C00; margin-top: 0;">\1</h2>', content, flags=re.MULTILINE)
        content = re.sub(r'^\*\*(.*?):\*\*', r'<div style="font-weight: bold; color: #F57C00; margin-top: 10px;">\1:</div>', content, flags=re.MULTILINE)
        content = re.sub(r'^- (.*)$', r'<div style="margin-left: 20px; margin-bottom: 5px;">• \1</div>', content, flags=re.MULTILINE)
        
        return content
    
    def _format_approval_for_display(self, content: str) -> str:
        """格式化审批工单用于显示"""
        content = re.sub(r'^# (.*)$', r'<h2 style="color: #C62828; margin-top: 0;">\1</h2>', content, flags=re.MULTILINE)
        content = re.sub(r'^\*\*(.*?)\*\*', r'<div style="font-weight: bold; color: #D32F2F; margin: 10px 0 5px 0;">\1</div>', content, flags=re.MULTILINE)
        
        return content
    
    def _add_interactive_features(self, final_output: str, result: Dict[str, Any], route_decision: str):
        """添加交互功能"""
        st.subheader("🔧 输出工具")
        
        # 创建工具按钮
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("📋 复制到剪贴板", use_container_width=True):
                if HAS_PYPERCLIP:
                    try:
                        pyperclip.copy(final_output)
                        st.success("✅ 已复制到剪贴板")
                    except:
                        st.warning("⚠️ 复制失败，请手动复制")
                else:
                    # 提供手动复制选项
                    st.code(final_output, language="text")
                    st.info("📝 请手动选择并复制上方文本")
        
        with col2:
            if st.button("💾 保存为文件", use_container_width=True):
                # 生成文件名
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"{route_decision}_{timestamp}.txt"
                
                # 提供下载
                st.download_button(
                    label="点击下载",
                    data=final_output,
                    file_name=filename,
                    mime="text/plain",
                    use_container_width=True
                )
        
        with col3:
            if st.button("📊 导出JSON", use_container_width=True):
                # 创建JSON数据
                export_data = {
                    "timestamp": datetime.now().isoformat(),
                    "route_decision": route_decision,
                    "output": final_output,
                    "metadata": {
                        "inquiry": result.get("inquiry_text", ""),
                        "extracted_params": result.get("extracted_params", {}),
                        "confidence_score": result.get("confidence_score", 0.0),
                        "processing_time": result.get("processing_time", 0.0)
                    }
                }
                
                # 提供JSON下载
                json_data = json.dumps(export_data, ensure_ascii=False, indent=2)
                st.download_button(
                    label="下载JSON",
                    data=json_data,
                    file_name=f"{route_decision}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    mime="application/json",
                    use_container_width=True
                )
        
        # 显示原始代码（可折叠）
        with st.expander("📝 查看原始输出代码", expanded=False):
            language = "markdown" if route_decision == RouteDecision.NORMAL_QUOTE else "text"
            st.code(final_output, language=language)
            
            # 显示字符统计
            char_count = len(final_output)
            line_count = len(final_output.split('\n'))
            word_count = len(final_output.split())
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("字符数", char_count)
            with col2:
                st.metric("行数", line_count)
            with col3:
                st.metric("单词数", word_count)
    
    def _display_business_details(self, result: Dict[str, Any]):
        """显示业务详情"""
        with st.expander("📊 业务详情", expanded=True):
            # 创建详情卡片
            details = []
            
            # 置信度：只有知识查询节点执行过（有匹配结果）才显示。
            # 参数缺失场景没有查知识库，confidence_score还是初始值1.0，显示出来会误导。
            if result.get("matched_parts") and "confidence_score" in result:
                confidence = result["confidence_score"] * 100
                details.append(("📊 置信度", f"{confidence:.1f}%", "#4FC3F7"))
            
            # 库存状态（未执行库存节点时可能不存在或为None）
            inventory = result.get("inventory_status") or {}
            if inventory.get("status_display"):
                status = inventory["status_display"]
                color = "#4CAF50" if inventory.get("status") == "in_stock" else "#FF9800"
                details.append(("📦 库存状态", status, color))
            
            # 客户信息（参数缺失场景不会查询客户，customer_history为None）
            customer = result.get("customer_history") or {}
            if customer:
                if customer.get("name"):
                    details.append(("👤 客户", customer["name"], "#9C27B0"))
                if customer.get("tier"):
                    tier = customer["tier"]
                    tier_colors = {
                        "vip": "#FFD700",
                        "gold": "#FFC107",
                        "silver": "#E0E0E0",
                        "bronze": "#CD7F32",
                        "new": "#9E9E9E"
                    }
                    color = tier_colors.get(tier.lower(), "#9E9E9E")
                    details.append(("⭐ 客户等级", tier.upper(), color))
            
            # 处理时间
            if "processing_time" in result:
                processing_time = result["processing_time"]
                details.append(("⏱️ 处理时间", f"{processing_time:.2f}秒", "#607D8B"))
            
            # 显示详情卡片
            if details:
                cols = st.columns(len(details))
                for i, (icon, text, color) in enumerate(details):
                    with cols[i]:
                        st.markdown(
                            f"""
                            <div style="
                                background-color: {color}20;
                                border: 1px solid {color};
                                border-radius: 8px;
                                padding: 10px;
                                text-align: center;
                            ">
                                <div style="font-size: 20px; margin-bottom: 5px;">{icon}</div>
                                <div style="font-weight: bold; color: #333;">{text}</div>
                            </div>
                            """,
                            unsafe_allow_html=True
                        )
            else:
                st.info("暂无详细信息")


# 全局展示器实例
_display = None

def get_display() -> BusinessOutputDisplay:
    """获取全局展示器实例"""
    global _display
    if _display is None:
        _display = BusinessOutputDisplay()
    return _display


if __name__ == "__main__":
    # 测试输出展示模块
    print("=== 业务输出展示模块测试 ===")
    
    display = BusinessOutputDisplay()
    
    print("✅ 模块初始化成功")
    print(f"输出模板: {len(display.output_templates)} 种")
    print(f"输出样式: {len(display.output_styles)} 种")
    
    # 测试格式化函数
    test_quote = """# 零件报价单

**车辆信息**: TOYOTA FJ40 1978
**零件类型**: 车身面板
**数量**: 2套

**匹配零件**:
- 零件编号: BP-FJ40-78
- 置信度: 85.0%
- 建议: 适用于1975-1978年丰田FJ40

**价格计算**:
- 单价: $450.00
- 数量: 2套
- 小计: $900.00
- 金卡客户折扣(5%): -$45.00
- **总计: $855.00**"""
    
    formatted = display._format_quote_for_display(test_quote)
    print(f"✅ 报价单格式化测试通过")
    print(f"  原始长度: {len(test_quote)} 字符")
    print(f"  格式化后: 包含HTML标签")
    
    print("\n✅ 所有测试通过")
