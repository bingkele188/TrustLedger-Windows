"""Generate editable course documents from the delivered implementation and evidence."""
from pathlib import Path
import json, re, hashlib, xml.etree.ElementTree as ET
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs/course'
E = ROOT / 'docs/evidence'
PROJECT = '基于 FISCO BCOS 的软件可信标识与供应链证据管理系统'
DATE = '2026年11月23日'
REF = json.loads((ROOT/'docs/references.json').read_text())


def font(run, size=11, bold=False, face='Songti SC'):
    run.font.name = 'Arial'
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0,0,0)
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), face)


def paragraph(d, text, style=None):
    p = d.add_paragraph(style=style)
    font(p.add_run(text))
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = Pt(18)
    p.paragraph_format.widow_control = True
    return p


def heading(d, text, level=1):
    p = d.add_paragraph(text, style=f'Heading {level}')
    p.paragraph_format.space_before = Pt(15 if level==1 else 10)
    p.paragraph_format.space_after = Pt(7)
    for r in p.runs: font(r, 16 if level==1 else 12, True, 'Heiti SC')
    return p


def table(d, headers, rows, widths=None):
    t=d.add_table(rows=1, cols=len(headers)); t.alignment=WD_TABLE_ALIGNMENT.CENTER
    t.autofit=False
    if widths is None: widths=[16/len(headers)]*len(headers)
    for c,w in zip(t.columns,widths): c.width=Cm(w)
    for c,w,h in zip(t.rows[0].cells,widths,headers): c.width=Cm(w); c.text=h
    repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
    for row in rows:
        cells=t.add_row().cells
        for c,w,v in zip(cells,widths,row): c.width=Cm(w); c.text=str(v)
    for ri,row in enumerate(t.rows):
        trpr=row._tr.get_or_add_trPr(); avoid=OxmlElement('w:cantSplit');trpr.append(avoid)
        for ci,c in enumerate(row.cells):
            c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            pr=c._tc.get_or_add_tcPr(); borders=OxmlElement('w:tcBorders')
            for side in ['top','left','bottom','right']:
                el=OxmlElement('w:'+side);el.set(qn('w:val'),'single');el.set(qn('w:sz'),'4');el.set(qn('w:color'),'D9D9D9');borders.append(el)
            pr.append(borders);m=OxmlElement('w:tcMar')
            for side in ['top','left','bottom','right']:
                el=OxmlElement('w:'+side);el.set(qn('w:w'),'90');el.set(qn('w:type'),'dxa');m.append(el)
            pr.append(m)
            if ri==0:
                s=OxmlElement('w:shd');s.set(qn('w:fill'),'E5EDF2');pr.append(s)
            for p in c.paragraphs:
                p.paragraph_format.space_after=Pt(1);p.paragraph_format.space_before=Pt(1);p.paragraph_format.line_spacing=Pt(15)
                if ci==0 and widths[ci]<2.1:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:font(r,10,ri==0)
    d.add_paragraph().paragraph_format.space_after=Pt(1)
    return t


def picture(d, path, caption, width=16):
    p=d.add_paragraph();p.paragraph_format.keep_with_next=True
    p.add_run().add_picture(str(path),width=Cm(width))
    shape=d.inline_shapes[-1];shape._inline.docPr.set('descr',caption)
    p=paragraph(d,caption);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    for r in p.runs:font(r,9)


def references(d, ids):
    heading(d,'参考资料')
    for rid,title,url in REF:
        if rid in ids:paragraph(d,f'[{rid}] {title}\n{url}').paragraph_format.keep_together=True


def start(kind, code, intro, outline):
    d=Document()
    s=d.sections[0];s.page_width=Cm(21);s.page_height=Cm(29.7)
    s.top_margin=Cm(2.1);s.bottom_margin=Cm(2.0);s.left_margin=Cm(2.5);s.right_margin=Cm(2.5)
    s.header_distance=Cm(0.9);s.footer_distance=Cm(0.9)
    for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Heading 3']:
        st=d.styles[name];st.font.name='Arial';st.font.color.rgb=RGBColor(0,0,0)
        st._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Songti SC')
        for b in st._element.xpath('.//w:pBdr'): b.getparent().remove(b)
    hp=s.header.paragraphs[0];font(hp.add_run('链证课程项目  |  '+kind+'  |  V2.0'),9)
    fp=s.footer.paragraphs[0];fp.alignment=WD_ALIGN_PARAGRAPH.CENTER
    font(fp.add_run('第 '),9);f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),'PAGE');fp._p.append(f);font(fp.add_run(' 页'),9)
    p=paragraph(d,'本科课程项目');p.paragraph_format.space_after=Pt(36)
    p=d.add_paragraph(kind,style='Title');p.paragraph_format.space_after=Pt(22)
    for r in p.runs:font(r,26,True,'Heiti SC')
    p=paragraph(d,PROJECT.replace(' 的软件',' 的\n软件'));p.paragraph_format.line_spacing=Pt(29)
    for r in p.runs:font(r,19,True,'Heiti SC')
    paragraph(d,'链证 TrustLedger  V2.0 重构实现版')
    for x in ['姓名  ____________________','学号  ____________________','班级  ____________________','指导教师  ________________']:
        p=paragraph(d,x);p.paragraph_format.space_after=Pt(10)
    paragraph(d,'文档编号 '+code+'    编制日期 '+DATE)
    paragraph(d,intro)
    paragraph(d,'阅读顺序：'+outline)
    paragraph(d,'依据2025年第十六届中国大学生服务外包创新创业大赛A13题目进行本科课程化实现。本文描述已交付的本机系统；不将本地多进程验证等同于异地联盟链生产验收。')
    d.add_page_break()
    d.core_properties.title=PROJECT+' '+kind;d.core_properties.author='项目作者';d.core_properties.subject='本科课程项目 V2.0';d.core_properties.comments=''
    return d


def save(d,name):
    path=OUT/name;d.save(path)
    return {'file':name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'paragraphs':len(d.paragraphs),'tables':len(d.tables),'images':len(d.inline_shapes)}


results=[]
d=start('项目设计书','LZ-DES-002','本设计书说明项目意义、赛题依据、建设内容、架构决策及交付范围。设计已落实为可在当前Mac运行的应用，重点是让软件身份、扫描证据、审核和发布形成可核验的业务过程。','背景与意义、目标与范围、总体设计、实施内容、验证与风险')
heading(d,'1 项目来源与建设意义')
paragraph(d,'项目选题为A13“基于分布式数字身份的软件可信标识系统”。原题涵盖分布式身份、软件物料清单、漏洞库、扫描和可视化管理，适合把区块链知识落实到软件工程流程。该赛事属于服务外包创新创业大赛，本项目按其A13完整题干明确任务范围。官方原题与公开设计说明书模板见参考资料R1、R2。')
paragraph(d,'软件通常依赖多个第三方组件。仅保存文件名、版本号和一份可修改的扫描报告，难以说明某次发布究竟采用了哪个文件、哪个漏洞库快照，以及由谁审核。链证以软件身份关联版本，用摘要绑定原文件和分析材料，再以独立审核和发布者签名形成可追溯记录。')
paragraph(d,'数据库承担检索和业务事务，联盟链承担多方可复查的授权、状态和摘要记录，原文文件保留在链下。区块链不能保证上传内容真实或软件没有漏洞；系统解决的是材料、责任账户与发布状态的一致性，不能替代代码审计。')
heading(d,'2 赛题目标与课程范围')
table(d,['原题方向','课程实现','验收依据'],[
['分布式身份工具','软件与组织身份、解析、修订、轮换、停用；提供CLI','真实链与HTTP集成'],
['至少两种格式及两类软件生态','SPDX 2.3、CycloneDX 1.7；Java与Node.js','120份官方Schema校验'],
['漏洞库与定期更新','Grype数据库导入、本机查询、每日检查、快照固定','目录数量及适配测试'],
['至少5节点与可信标识','5个FISCO验证节点、4份业务合约','链状态、故障及合约测试'],
['扫描和可视化管理','任务、审核、签名发布、文件核验、图表与证据导出','端到端与界面验收']],[3.5,8.1,4.4])
paragraph(d,'原题的技术描述存在口径差异：部分任务条目列举Fabric、长安链，推荐技术又允许FISCO BCOS。本项目按课程要求选用FISCO BCOS，不据此宣称已满足比赛全部技术评审条件。选题依据为2025年官方题干，本版在2026年课程环境中实现与验证。')
paragraph(d,'本版交付浏览器应用、三类CLI能力、后端、四份合约、数据库迁移、启动和备份脚本、测试与课程文档。当前支持Apple芯片Mac。早期方案中的六角色、任意草稿编辑、100MB上传、自动24小时备份和1000资产容量验收未作为已完成成果；相应差异在需求文档逐项保留。')
heading(d,'3 总体架构')
paragraph(d,'采用模块化单体。Vue负责页面与交互，Spring Boot中的业务模块按API、应用服务、领域规则、端口、适配器分层；MySQL保存业务关系、持久任务及待上链命令。扫描工具与FISCO SDK置于适配层，业务服务通过接口调用，避免控制器直接拼接数据库查询或访问区块链。')
picture(d,ROOT/'docs/architecture/04_课程报告总览.png','图1 已实现总体架构  详细交互图见同目录可编辑draw.io附件')
heading(d,'3.1 模块职责')
table(d,['模块','职责'],[(x[0],x[1]) for x in json.loads((ROOT/'docs/modules.json').read_text())],[3.5,12.5])
heading(d,'3.2 技术选型及原因')
table(d,['技术','选用原因','边界'],[
['Java21与Spring Boot3.5','成熟事务、安全会话及依赖管理','一个后端进程，非微服务集群'],
['MySQL8.4与Flyway','行锁、唯一约束、迁移及持久队列','业务查询仍依赖数据库可用性'],
['FISCO BCOS3.16.4','联盟链权限、合约调用和本机节点部署','5节点同一主机，共享故障域'],
['Syft1.57.2与Grype0.122.1','现成组件识别与漏洞匹配引擎','能力归属于上游工具'],
['Vue3与ECharts6','组件化页面、依赖图和严重度图表','图中只显示输入声明的依赖'],
['本机内容寻址存储','保存原字节，读取时重算摘要','无自动孤立对象回收']],[4,6.3,5.7])
heading(d,'4 关键设计决策')
heading(d,'4.1 业务与链上状态一致性',2)
paragraph(d,'一次请求先在同一数据库事务中保存业务意图和chain_commands命令。后台按原操作编号提交；仅在成功回执或已执行操作校验通过后更新业务投影。超时表示结果不明，保留UNKNOWN并继续核查，不直接显示已上链，也不产生一个新的业务操作编号。')
paragraph(d,'合约记录操作载荷和执行账户；恢复时重建ABI载荷摘要并比较签名者。事件回补按完整区块扫描，使用复合主键去重，并在同一事务中推进游标。该机制覆盖回执丢失、后端重启和重复事件场景，但数据库与区块链之间不存在跨系统ACID事务。')
heading(d,'4.2 可恢复分析与证据固定',2)
paragraph(d,'扫描任务通过MySQL队列领取，租约30秒、心跳5秒，执行代次用于阻止旧工作者覆盖新结果，最多尝试3次。每次分析固定原包、工具版本和漏洞库快照。复扫创建独立记录，旧报告及发布材料保持不变。')
heading(d,'4.3 身份与发布授权',2)
paragraph(d,'用户链交易账户与软件身份声明密钥分开。身份文档保留修订和历史公钥，轮换要求旧授权及新密钥持有证明。发布签名绑定网络、合约、软件、版本、证据、nonce和有效期；审核者必须同组织且不同于提交者，管理员也不能自审。')
heading(d,'4.4 前端与使用形式',2)
paragraph(d,'交付形式是本机B/S应用：双击启动脚本后在浏览器使用，无需部署公网。前端参考Awesome DESIGN.md中的Supabase风格，采用深色导航、白色工作区和绿色主要操作；字体使用系统字体。页面围绕资产、身份、分析、漏洞、发布、核验和运维组织，设计规范参考不等于复用商城页面代码。')
heading(d,'5 工作内容与成果归属')
table(d,['工作项','本项目完成内容','公开材料关系'],[
['需求与架构','需求追踪、模块边界、状态机、接口和关系模型','参考官方题干与公开模板结构'],
['后端与存储','业务编排、持久任务、事务命令、文件与密钥适配','借鉴Dependency-Track的设计思路，重新实现'],
['证据建模','区分包、原文件、依赖、漏洞与分析轮次','参考GUAC，未嵌入其GraphQL服务'],
['身份和链','DID生命周期、四合约、签名与恢复','调用FISCO SDK；参考WeIdentity结构'],
['界面和工具','Vue页面、交互、CLI、启停与备份','参考设计规范；未复制商城前后端'],
['测试和文档','真实链、故障、性能、恢复证据及正式报告','上游测试与本项目测试分别记录']],[3,8,5])
paragraph(d,'该项目由AI辅助实现和整理。课程作者应实际运行、理解并核验源码，按课程规定披露AI协助；本报告不虚构个人独立完成工时。开源代码、直接依赖和设计参考的版本及许可证见NOTICE.md。')
heading(d,'6 实施与验证安排')
paragraph(d,'先建立独立V2目录与网络，保留旧版；再验证上游示例和实际调用方式，建立端口与事务边界，完成纵向业务流程后增加故障恢复和权限测试。最终以固定版本构建包、真实测试证据、四份课程文档和可编辑架构图交付。')
table(d,['阶段','可检查成果'],[['资料与设计','固定Git提交、原测试记录、需求矩阵'],['核心实现','模块化后端、Vue页面、4份合约、4次数据库迁移'],['联调与验证','双生态扫描、双格式材料、独立审核、真实文件核验'],['可靠性验证','重复操作、会话权限、任务重启、节点暂停、备份恢复'],['交付','启动程序、源码、测试、来源说明、DOCX文档及架构图']],[4,12])
heading(d,'7 风险与后续扩展')
paragraph(d,'本机管理员与密钥托管服务在信任边界之内，拥有主密钥与数据库权限的人可能影响签名操作。生产部署需增加独立组织主机、外部密钥管理、访问控制与审计。当前不使用硬件钱包或外部签名服务。')
paragraph(d,'漏洞匹配依赖上游数据质量和版本识别，未发现匹配不能解释为没有漏洞。跨来源别名未做完整语义去重，CVSS4只有分数而无兼容等级时保留UNKNOWN。后续可增加别名合并、跨组织审核策略、独立验证器、多主机故障测试和容量基准，这些不计入当前完成项。')
references(d,['R1','R2','R3','R4','R5','R6','R10'])
results.append(save(d,'链证_项目设计书_V2.0.docx'))

# Requirements
D=start('软件需求规格说明书','LZ-SRS-002','本文将当前课程范围转为可检查的需求、业务约束和验收条件。功能状态与实现和测试报告对应；“已实现课程范围”表示保留了与早期更大范围方案的差异。','用户与权限、业务用例、功能需求、数据接口、非功能要求及范围差异')
heading(D,'1 适用范围与术语')
paragraph(D,'系统服务于本机课程演示中的软件发布者、审核者和验证者。使用者可以登记软件身份，上传软件包或物料清单，生成分析材料，完成独立审核、签名发布和文件核验。服务器仅监听127.0.0.1，浏览器与API同源。')
table(D,['术语','含义'],[['DID','本项目的软件或组织标识，包含网络创世摘要、group0和UUID'],['SBOM','软件物料清单；本版输出SPDX2.3和CycloneDX1.7'],['分析轮次','一次固定输入与漏洞库快照的扫描记录'],['内容摘要','原字节SHA-256，不能与区块链交易哈希混为一谈'],['操作编号','一次业务命令的唯一标识，重试保持不变'],['UNKNOWN','缺少足够链上信息，不能推断有效或无效']],[3.2,12.8])
heading(D,'2 用户角色与权限')
table(D,['操作','ADMIN','PUBLISHER','REVIEWER','READER'],[
['创建组织和成员','允许','禁止','禁止','禁止'],['创建软件与版本','允许','允许','禁止','禁止'],['修改身份与签名发布','本人所有','本人所有','禁止','禁止'],['分析审核','同组织且非本人','禁止','同组织且非本人','禁止'],['读取与文件核验','本组织','本组织','本组织','本组织'],['平台与漏洞库管理','允许','禁止','禁止','禁止']],[6.0,2.5,2.5,2.5,2.5])
paragraph(D,'权限必须在服务端校验，不能依赖隐藏按钮。跨组织访问应返回拒绝或不可见结果；管理员身份不赋予自审权限。当前提供账号和组织创建，不提供已有账号的角色变更与停用界面。')
heading(D,'3 主要业务用例')
for title,pre,flow,post,alt in [
('UC01 登记软件身份','已登录且拥有创建权限，链可用','填写名称、组织内唯一slug、生态和说明；保存软件与身份命令；后台提交合约','身份与软件为ACTIVE，并可解析文档与链上修订','slug冲突拒绝；链结果不明保留PENDING并重查'),
('UC02 上传版本与分析','软件身份有效，漏洞库READY','上传ZIP或SBOM；保存不可变版本；后台生成双格式SBOM并扫描，提交证据摘要','报告记录组件、漏洞、工具、快照及原文件摘要','非法文件立即拒绝；工具错误或过期租约不产生成功结论'),
('UC03 独立审核','报告证据已上链，审核者具备权限','审核者查看报告和材料，填写意见，批准或拒绝','审核决定与账户写入合约，并更新本地状态','提交者自审、跨组织审核或重复状态变更拒绝'),
('UC04 签名发布','软件所有者，分析已独立批准且版本未发布','锁定发布者nonce；生成并签署发布意图；写入待上链命令','回执确认后发布为ACTIVE，保存完整签名材料','并发提交只生成一个有效发布；超时不显示成功'),
('UC05 文件核验与导出','已登录且可访问目标发布','选择发布并可上传待验原文件；逐项比较文件、证据、签名及链状态','返回VERIFIED、RECORD_VERIFIED、INVALID或UNKNOWN及检查明细','文件不同返回INVALID；链不可用返回UNKNOWN；导出不含私钥'),
('UC06 轮换或停用身份','身份有效，操作者为所有者','校验预期修订；生成轮换证明或提交停用；等待链确认','历史文档与公钥保留；停用后禁止新增分析和发布','旧修订冲突拒绝；不能把停用理解为删除历史记录')]:
    heading(D,title,2)
    paragraph(D,'前置条件：'+pre+'。基本流程：'+flow+'。')
    paragraph(D,'后置条件：'+post+'。异常路径：'+alt+'。')
heading(D,'4 功能需求与追踪')
paragraph(D,'编号沿用课程功能基线FR01至FR30。以下内容同时作为演示验收清单；证据列指出可复核的测试类别，具体测试输入、输出与边界见测试报告。')
req=json.loads((ROOT/'docs/requirements-map.json').read_text())
table(D,['编号与功能','可验收行为及范围','证据'],[(f'FR{x[0]}\n{x[1]}',x[2]+'。'+x[3],x[4]) for x in req],[3.4,9.4,3.2])
heading(D,'5 数据与输入约束')
table(D,['对象','约束'],[['账号','用户名唯一；密码至少10字符且UTF-8长度不超过72字节；BCrypt存储'],['软件','名称最多100字；slug在组织内唯一；生态为Java或Node.js'],['版本','同一软件的版本标签唯一；保存后不可覆盖原文件'],['上传','最大32MB；ZIP展开最大512MB且最多10000条目；拒绝越界路径、符号链接、加密与损坏包'],['SBOM','JSON须通过内置官方Schema；不根据上传的schema地址请求外网'],['发布','必须绑定一个已审核分析；nonce单调使用，签名有效期参与校验'],['审计与原文','记录业务意图及结果；原文不可变，读取时重算摘要']],[3.1,12.9])
heading(D,'6 外部接口与页面需求')
paragraph(D,'浏览器通过/api下的39个操作访问后端；会话使用HttpOnly Cookie，写请求携带X-CSRF-TOKEN。首次初始化与登录后应重新获取CSRF令牌。异步创建接口当前返回HTTP200和PENDING或QUEUED对象，调用方必须继续查询，不能仅凭HTTP成功判断已上链。完整接口定义见docs/api/openapi.json。')
paragraph(D,'前端包含总览、软件资产、身份管理、分析中心、漏洞目录、发布记录、证据核验、平台状态和组织成员九个业务页面。失败、加载、无数据、待确认必须有可理解的状态说明；窄屏表格在容器内滚动，操作按钮不被导航遮挡。')
paragraph(D,'命令行提供identity、sbom和scan三类主要能力，并支持发布、核验及导出。独立SBOM生成可以不启动Web服务，仍需本机工具及预构建JAR进行官方Schema校验；身份与扫描命令通过本机API使用同一权限体系。')
heading(D,'7 非功能需求与验收口径')
table(D,['编号','要求与测量口径','当前证据'],[
['NFR01','身份创建目标10秒内，从提交至ACTIVE计时','60次均通过；0.7秒轮询精度'],
['NFR02','SBOM阶段目标30秒内，记录输入规模','6组固定样本各10次；不外推所有项目'],
['NFR03','漏洞匹配阶段目标300秒内','固定快照的60轮工具测量通过'],
['NFR04','响应及时，区分读取与写链耗时','60资产、10并发、60秒读取测试'],
['NFR05','身份、组织、角色及CSRF防护','HTTP负向测试；没有进行外部安全审计'],
['NFR06','崩溃后任务可接续，不覆盖新代次结果','真实Java进程中断后恢复'],
['NFR07','五节点状态真实，链故障不返回成功','节点暂停5种情形验证'],
['NFR08','原文和密钥持久化，备份可验证','537文件冷备份恢复；非自动24h RPO'],
['NFR09','架构边界可维护、构建可复核','3项ArchUnit规则、固定版本及摘要'],
['NFR10','本机可启动，页面可用于演示','Apple M5实测；其他平台未验收']],[1.7,9.0,5.3])
heading(D,'8 交付范围差异与未覆盖内容')
paragraph(D,'以下内容未记为通过：旧方案1000资产与5000版本容量、100MB文件上传、六角色体系、任务主动取消、任意草稿编辑、跨来源漏洞语义合并、通用区块浏览器、完全独立的离线链验证器、自动24小时备份及异地主机故障演练。现有范围调整是课程实现记录，并不代表教师或赛事已经认可这些差异。')
paragraph(D,'交付验收应以当前源码、可运行包和实测记录为共同依据。新增需求应先修改本规格、接口与测试，再改变实现；不得只改页面完成状态。')
references(D,['R1','R2','R7','R11','R12'])
results.append(save(D,'链证_需求规格说明书_V2.0.docx'))

# Implementation
D=start('项目设计与实现报告','LZ-IMP-002','本报告按实际代码说明模块边界、数据模型、业务流程、合约约束、界面和运行方式，供代码检查和课程答辩使用。目录中的类名、表名和状态对应当前V2实现。','工程结构、数据库、身份与分析、链上确认、安全、界面、接口、部署和代码来源')
heading(D,'1 运行结构与工程组织')
paragraph(D,'本系统是模块化单体B/S应用。后端部署一个Java进程，启动脚本同时管理私有MySQL与五个FISCO节点。浏览器访问4192端口；数据库13316，节点RPC为21200至21204，节点P2P为31300至31304。全部为本机课程网络，与旧版应用及其端口分离。')
picture(D,ROOT/'docs/architecture/04_课程报告总览.png','图1 本机系统实现结构')
table(D,['目录','主要内容'],[['frontend/src','Vue页面、通用组件、状态与API访问'],['src/main/java/cn/trustledger','8个业务模块和platform基础设施模块'],['src/main/resources/db/migration','V1至V4数据库迁移'],['src/main/resources/contracts','编译后的ABI与字节码'],['contracts','Solidity合约源码'],['scripts 与 cli','构建、启停、备份、工具下载及命令行'],['tests 与 src/test','HTTP、故障、性能及Java测试'],['docs','接口、架构、来源、证据、截图与课程文档'],['runtime','本机生成的数据、密钥、日志和节点；不进入公开源码包']],[5,11])
heading(D,'1.1 分层与依赖规则',2)
paragraph(D,'API层负责输入绑定和响应，应用层负责权限、业务状态和事务，领域对象表达身份与摘要等基础约束，端口定义数据库、文件、签名与区块链能力，适配器调用MyBatis、文件系统、工具进程和FISCO SDK。ArchUnit测试禁止API与应用层直接依赖adapter，禁止domain依赖Spring、JDBC或FISCO。')
table(D,['模块','入口与实现定位'],[(x[0],x[2]) for x in json.loads((ROOT/'docs/modules.json').read_text())],[3.0,13])
heading(D,'2 关系模型与持久化')
paragraph(D,'核心关系是组织拥有用户和软件，软件与身份共享主键，软件拥有多个不可变版本，每个版本可以有多个分析轮次，一个版本最多形成一个发布记录。分析关联固定漏洞库快照，组件、依赖和发现项按分析轮次隔离。')
table(D,['表或表组','主键和关键约束','用途'],[
['organizations / actors','组织ID；用户名唯一；外键关联组织及key_id','组织、用户、角色、链账户'],
['signing_keys','UUID；加密密钥密文','交易和声明密钥托管'],
['identities','UUID；DID唯一；revision / key_revision','身份当前状态'],
['identity_revisions','identity_id + revision','文档摘要与历史公钥'],
['software','主键引用identity；UNIQUE(org,slug)','资产信息及所有者'],
['versions','UUID；UNIQUE(software_id,label)','不可变原件与版本'],
['artifacts','SHA-256主键；长度和媒体类型','原文文件索引'],
['vulnerability_snapshots','UUID；digest唯一','数据库快照与导入状态'],
['vulnerabilities','snapshot + source + vulnerability_id','漏洞主记录及变体JSON'],
['settings','name主键','READY快照指针和初始化设置'],
['analyses','UUID；关联version与snapshot','分析状态和报告摘要'],
['components / dependencies','run_id与文档引用复合键','组件及声明的依赖关系'],
['findings','自增ID；run_id索引','匹配来源、编号与修复版本'],
['publications','UUID；version_id唯一','发布签名、清单和状态'],
['jobs','UUID；状态与租约领取索引','持久任务、心跳和fence'],
['chain_commands','UUID；operation_hash唯一','待上链意图和回执'],
['chain_events','network + group + tx + log ordinal','事件去重与原始材料'],
['chain_cursors','network + group','下一个待扫描区块'],
['audit','自增ID；记录actor及entity','关键操作审计']],[4.6,6.0,5.4])
paragraph(D,'V1创建核心表，V2补充漏洞变体字段，V3以设置行实现首次初始化互斥，V4增加漏洞库同步互斥。Flyway自动执行迁移；已执行的文件不应直接修改，后续模式变更应追加新版本。文件写入与MySQL事务分别提交，因此可能存在没有业务引用的文件，当前保留供人工检查，不宣称具有自动垃圾回收。')
heading(D,'3 账号权限与密钥管理')
paragraph(D,'Spring Security处理会话与CSRF，JSON登录显式调用会话策略，登录后更新CSRF令牌，退出使会话失效。密码采用BCrypt成本12，长度限制同时检查字符和UTF-8字节。会话Cookie设置HttpOnly、SameSite Strict，默认空闲超时两小时；本机HTTP不作为公网传输配置。')
paragraph(D,'KeyVault为密钥密文提供AES-GCM加密，主密钥保存在runtime/master.key，权限600。数据库已有密钥而主密钥缺失时启动失败，避免静默生成新密钥导致历史材料不可用。用户交易账户与每个身份的声明密钥分开；备份必须同时包含数据库、主密钥、节点和原文。')
heading(D,'4 身份生命周期')
paragraph(D,'身份格式为did:trustledger:<完整创世摘要>:group0:<UUID>。创建时生成文档、原字节摘要及合约命令；文档修订与密钥修订分别记录。DID文档可解析到历史修订，并核对对应链上摘要。该方法为课程自定义方法，不宣称已登记到外部方法注册表或通过全套互操作认证。')
paragraph(D,'普通文档更新要求预期修订号等于当前值；密钥轮换增加密钥修订并验证旧授权和新密钥证明；停用保留历史材料，禁止新分析和新发布。发布验证使用签名时的历史公钥，因此换钥后旧签名仍能重算，但当前身份停用会使当前有效性结论改变。')
heading(D,'5 上传与分析实现')
paragraph(D,'版本上传限制32MB。安全解压逐项检查规范化路径、符号链接、加密标记、条目数和展开长度，不执行源码、安装脚本或构建脚本。Java输入识别JAR等静态材料，Node.js输入识别锁文件。上传的SBOM通过官方Schema后再归一化；未识别出组件不能作为安全证明。')
paragraph(D,'SyftGrypeEngine生成SPDX2.3及CycloneDX1.7，将输入摘要、两种清单摘要、报告摘要、快照摘要、工具版本和阶段耗时写入分析清单。OfficialSchemaValidation采用NetworkNT1.5.9及本地官方Schema，禁用从输入schema链接任意取回资源。')
paragraph(D,'组件、原文件、依赖和漏洞分别建模。依赖边仅来自文档明确声明的引用；转换缺失引用时不推测一条看似完整的依赖图。报告计数按漏洞编号字符串区分，跨来源别名尚未完成语义合并。')
paragraph(D,'完整上传扫描时序见架构附件第2页。数据库事务先保存版本和QUEUED任务，后台执行工具，在完成时再次核对fence，写入结果及存证命令；待回执确认后分析才进入RECORDED。')
heading(D,'5.1 漏洞库及可复现快照',2)
paragraph(D,'目录适配器读取Grype6.1.10格式的SQLite数据库，按来源与编号聚合重复记录，同时保留每个版本范围变体。当前快照导入1,096,291个来源与编号组合、1,189,955个变体和429,815个严格去重CVE。这些数量不是三个可相加的漏洞总数。')
paragraph(D,'后台每24小时检查，管理员也可手动触发。新快照经过摘要校验与导入后才切换READY指针；失败时保留旧快照。分析开始时固定快照，而非在任务中途切换。此适配器只针对已验证的6.1.10数据库模式，未来格式变化需新增兼容适配。')
heading(D,'5.2 持久化任务',2)
paragraph(D,'DurableJobs通过SELECT FOR UPDATE SKIP LOCKED领取任务，两个工作者使用30秒租约和5秒心跳。每次重新领取增加fence；只有持有当前代次且租约有效的执行者可以完成任务。失败最多重试三次，错误保存到任务记录。进程重启后过期租约可被重新领取，不依赖内存队列。')
heading(D,'6 合约与链上确认')
table(D,['合约','责任','关键约束'],[
['OrganizationRegistry','成员组织和角色授权','根账户管理成员；业务合约查询同组织权限'],
['SoftwareIdentityRegistry','身份创建、更新、轮换与停用','所有者、预期修订、历史公钥、轮换证明'],
['ScanEvidenceRegistry','存证与独立审核','原件和清单摘要、同组织、禁止自审'],
['SoftwareReleaseRegistry','签名发布和撤销','审核批准、nonce、期限、域绑定、历史状态']],[5.2,5.0,5.8])
paragraph(D,'四份业务合约使用OperationLedger统一防重复操作。发布意图包含网络和合约域、软件与版本标识、证据摘要、nonce及期限；ECDSA验证限制lower-S形式，避免可塑性。合约检查不依赖前端按钮状态。')
paragraph(D,'CommandSubmission要求已经处于业务事务中，业务写入和命令插入一起提交或回滚。发布时锁住发布者行序列化nonce获取。ChainDispatcher先查询原操作是否已经执行，再决定发送交易；成功回执需检查业务返回结果。UNKNOWN会延迟重查，不会被解释为FAILED或CONFIRMED。')
paragraph(D,'OperationPayload根据官方ABI编码重建OperationLedger使用的载荷摘要。恢复时同时比较载荷与签名账户；对于动态参数，保留原始ABI偏移再去除操作编号字段。静态与动态编码均有真实链测试。发生冲突时显式拒绝本地投影，原始链事件仍保留。')
paragraph(D,'回补器按完整区块处理事件；事件唯一键由网络、群组、交易哈希与日志序号组成。数据库投影和游标推进在同一事务中完成，游标用比较更新防止竞争推进。即使重放同一区块，也不会重复插入事件或新建一笔发布。')
heading(D,'6.1 状态及异常语义',2)
table(D,['对象','主要状态与转换'],[['身份','PENDING → ACTIVE；更新和轮换待确认后切换修订；DEACTIVATED保留历史'],['分析','QUEUED → EVIDENCE_PENDING → RECORDED → REVIEW_PENDING → APPROVED或REJECTED；执行中状态见关联jobs，失败保留原因'],['任务','QUEUED → RUNNING → SUCCEEDED；失败重试，超限FAILED'],['链命令','NEW → SENDING → CONFIRMED；结果不明UNKNOWN，明确拒绝FAILED'],['发布','PENDING → ACTIVE；撤销确认后REVOKED；失败记录原因'],['验证','VERIFIED为提供文件且检查通过；RECORD_VERIFIED只核记录；INVALID或UNKNOWN给出明细']],[3,13])
heading(D,'7 核验与证据导出')
paragraph(D,'VerificationService对实际输入文件、链下证据原文、发布签名、发布合约、审核证据、历史身份、当前身份状态与撤销状态分别检查。未上传文件时只报告记录验证，链不可用时相关检查为UNKNOWN。界面明确提示结果表示一致性，不代表软件无漏洞。')
paragraph(D,'导出包含SPDX、CycloneDX、原始报告、分析清单、发布材料和验证结果六份公开JSON文件，不含任何私钥。导出包可以辅助核对材料，但当前未交付脱离本系统、独立验证所有链状态的通用验证器。')
heading(D,'8 页面与交互实现')
paragraph(D,'界面按任务分为九个业务页面，图表按需加载ECharts的饼图与关系图组件。状态、按钮和表单遵循相同视觉规范；业务请求失败时显示原因，不用假数据代替错误结果。文件核验区同时显示是否提供原件，避免把仅核记录的结果误读为文件验证。')
for p,c in [(ROOT/'docs/screenshots/最终总览.jpg','图2 工作台总览与实际业务数据'),(ROOT/'docs/screenshots/最终平台状态.jpg','图3 五节点状态和链命令')]:
    if p.exists():picture(D,p,c)
heading(D,'9 接口与错误处理')
paragraph(D,'以下为当前接口清单摘要，完整路径参数、请求体及安全声明在openapi.json。未登录返回401，权限或CSRF失败返回403，找不到返回404，修订或状态冲突返回409，输入错误按400或413处理，服务不可用不转换成业务成功。响应模型采用可扩展对象表示，接口文档不声称已完成所有字段的强类型模式。')
routes=json.loads((ROOT/'docs/api/routes.json').read_text())
if isinstance(routes,dict): routes=routes.get('routes',[])
api=json.loads((ROOT/'docs/api/openapi.json').read_text())
rows=[]
for path, methods in api['paths'].items():
    for method, op in methods.items():
        if method in ['get','post','put','delete','patch']:
            rows.append([method.upper(),path,op.get('summary','')])
table(D,['方法','路径','用途'],rows,[1.7,9,5.3])
heading(D,'10 部署备份与开发')
paragraph(D,'在当前Mac双击“启动链证.command”即可打开应用；关闭启动终端或执行“停止链证.command”会停止本项目拥有的进程。运行预构建包需要JDK21、MySQL8.4及Python3，首次工具下载需要网络。源码重建另需Node.js22以上与Maven；setup.py固定下载版本和校验摘要。')
paragraph(D,'应用启动后执行Flyway迁移、建立五节点网络和四份合约，首次进入创建管理员。漏洞库首次下载导入较大，应等待READY后扫描。新副本生成新网络和账户，不携带本机演示密码。release目录提供预构建JAR与SHA256SUMS；启动使用按摘要命名的只读运行副本，避免构建替换正在使用的JAR。')
paragraph(D,'冷备份流程为停止服务、复制数据库及节点原文与密钥、逐文件生成清单并校验。恢复目标必须是新目录，先核对所有长度和摘要，再替换运行目录并保留原目录。backup.py默认不覆盖原数据；私有备份含密钥，不能加入课程源码公开包。')
heading(D,'11 源码研究与实际复用')
paragraph(D,'Dependency-Track选定提交运行文件存储15项和重试13项测试；参考其任务领取、租约和存储抽象，重新实现MySQL任务及原字节内容寻址存储。GUAC运行3个包、21个顶层测试，参考证据对象和来源表达；没有复制Go服务或部署整套图数据库。')
paragraph(D,'FISCO Java SDK3.7.0编译442份源码并运行31项原始密码学测试，SDK是直接依赖。WeIdentity发布分支运行7项离线工具测试，原不可用的2.9.3-SNAPSHOT依赖替换为2.9.3，仅用于研究验证，没有嵌入其运行服务。合计87个选定上游顶层用例通过，不表示四个完整平台均已部署运行。')
paragraph(D,'商城项目只提供传统用户、业务处理、数据库与文件目录的对照背景。本V2未复制其JSP、Servlet、SQLite或购物业务代码；具体业务、Vue页面、四合约、测试脚本和课程材料由本项目重新编写。Syft、Grype、Schema和SDK等已有能力按许可证使用，不列为自行研发的检测算法。')
references(D,['R3','R4','R5','R6','R7','R8','R9','R10','R11','R12','R13'])
results.append(save(D,'链证_设计与实现报告_V2.0.docx'))

# Test report
D=start('项目测试报告','LZ-TST-002','本报告记录2026年11月22日至23日在当前Mac实际执行的验证，包括单元、数据库、真实链、业务闭环、故障、性能及恢复。计数按照各自测试粒度分别给出，不把性能轮次或嵌套子测试混成一个通过总数。','环境和方法、自动化测试、业务用例、性能、故障恢复、界面和结论')
heading(D,'1 环境与证据约定')
table(D,['项目','实测配置'],[['硬件','Apple M5，16GiB内存，10逻辑核心'],['系统','macOS26.6.2，Apple Silicon arm64'],['后端','JDK21，Spring Boot3.5.16，MyBatis3.0.4'],['数据库','MySQL8.4，私有13316端口，Flyway V1至V4'],['区块链','FISCO BCOS3.16.4，5验证节点，4业务合约'],['扫描工具','Syft1.57.2，Grype0.122.1，数据库模式6.1.10'],['前端','Vue3.5.46，TypeScript5.9.3，Vite7.3.8，ECharts6.1'],['数据','固定ZIP、真实漏洞库、隔离测试组织和测试账户']],[3.2,12.8])
paragraph(D,'所有测试发生在一台Mac上。节点暂停模拟进程失联，不代表主机损毁或拜占庭攻击。测试记录保存于docs/evidence，包含时间、输入规模、结果和边界；JUnit只摘录用例结果与计数，不公开可能带环境信息的完整运行属性。')
heading(D,'2 自动化测试汇总')
table(D,['类别','数量与结果','覆盖内容'],[['Java默认测试','25项通过','密码与存储7、ZIP及SBOM6、架构3、Schema6、载荷3'],['真实链合约测试','25项通过','身份、审核、签名、防重放、同操作恢复'],['真实MySQL测试','7项通过','事务回滚、唯一性、任务领取、租约和游标'],['Schema语料','1个测试入口，120份文档通过','60对SPDX与CycloneDX'],['漏洞库适配','3项通过','重复记录、变体和CVE计数'],['HTTP集成','25项通过','权限、身份修订、双生态、审核、发布与撤销'],['进程与投影恢复','2项通过','扫描中断后接续；原交易恢复且事件不重复'],['节点故障','5种情形通过','4节点确认、3节点等待、离线UNKNOWN及恢复'],['CLI与冷恢复','均通过','三类工具、退出会话、备份逐文件校验']],[4.2,4.9,6.9])
heading(D,'2.1 Java测试明细',2)
junit=[]
for p in sorted((ROOT/'target/surefire-reports').glob('TEST-*.xml')):
    root=ET.parse(p).getroot()
    name=root.attrib['name'].split('.')[-1]
    cases=[]
    for c in root.findall('testcase'):
        status='FAIL' if c.find('failure') is not None or c.find('error') is not None else ('SKIP' if c.find('skipped') is not None else 'PASS')
        cases.append({'name':c.attrib['name'],'result':status})
    junit.append({'suite':name,'tests':int(root.attrib['tests']),'failures':int(root.attrib['failures']),'errors':int(root.attrib['errors']),'skipped':int(root.attrib['skipped']),'seconds':float(root.attrib['time']),'cases':cases})
if (E/'java-test-summary.json').exists():
    recorded={x['suite']:x for x in json.loads((E/'java-test-summary.json').read_text())['suites']}
    recorded.update({x['suite']:x for x in junit})
    junit=[recorded[k] for k in sorted(recorded)]
if junit:
    (E/'java-test-summary.json').write_text(json.dumps({'generatedAt':DATE,'suites':junit},ensure_ascii=False,indent=2))
    table(D,['测试类','数量','失败','说明'],[[x['suite'],x['tests'],x['failures']+x['errors'],'用例名称见java-test-summary.json'] for x in junit],[7.3,1.5,1.5,5.7])
paragraph(D,'默认Java测试与chain、database、benchmark标签分开运行。数据库并发测试时关闭应用工作线程，避免后台领取测试夹具；合约测试部署独立测试合约，不覆盖应用部署。格式化之后重新构建通过，最终JAR摘要在release/SHA256SUMS。')
heading(D,'3 HTTP业务与安全测试')
http=json.loads((E/'http-integration.json').read_text())
translations=['未登录读取被拒绝','禁止重复初始化','错误CSRF被拒绝','登录后CSRF轮换','退出后会话失效','只读账号不可写或管理','跨组织数据和下载隔离','审核者不能发布','文档更新保留历史','过期修订号被拒绝','换钥保留历史文档','换钥前发布仍可验证签名','身份解析核对链上修订摘要','导出六份公开材料','Java真实扫描生成双格式报告','未审核不可发布','SPDX输入转换并分析','CycloneDX输入转换并分析','重复版本被拒绝','复扫保留旧分析','拒绝审核阻止发布','并发发布只产生一条有效记录','撤销改变有效性且保留签名','停用改变有效性且保留历史','停用身份不能新增分析']
table(D,['用例','操作与预期','结果'],[[f'HTTP-{i+1:02d}',translations[i],x['result']] for i,x in enumerate(http['cases'])],[2.1,11.9,2])
paragraph(D,'另外执行完整Node.js链路：登记软件、上传ZIP、等待真实扫描、自审返回403、独立审核、签名发布、上传原件核验为VERIFIED，篡改文件核验为INVALID。first-real-flow.json保存其中一次通过的发布及检查项；后续身份停用测试不会改写这份历史测试记录。')
heading(D,'4 性能测试')
heading(D,'4.1 身份与读取',2)
perf=json.loads((E/'identity-and-read-performance.json').read_text())
i=perf['identity'];r=perf['read']
table(D,['场景','规模','结果'],[['真实身份创建','60次顺序创建，轮询至ACTIVE',f"中位数{i['medianSeconds']:.3f}秒；P95 {i['p95Seconds']:.4f}秒；最大{i['maxSeconds']:.4f}秒"],['资产分页读取','60个真实资产，10并发，60秒',f"{r['requests']}次请求；{r['errors']}错误；P95 {r['p95Seconds']:.6f}秒"]],[3.5,5.3,7.2])
paragraph(D,'身份计时包含请求及0.7秒间隔的状态轮询，首个资产还会创建组织身份。读取测试仅覆盖60资产组织和每页30条的数据集，不证明早期1000资产、5000版本容量目标。')
heading(D,'4.2 双生态工具阶段',2)
perf=json.loads((E/'performance.json').read_text())
table(D,['生态与名义输入','识别组件','轮次','SBOM中位秒','扫描中位秒'],[[f"{x['ecosystem']} {x['inputCount']}",x['runs'][0]['components'],len(x['runs']),x['medianRepeatedSbomSeconds'],x['medianRepeatedScanSeconds']] for x in perf['cases']],[4.5,2.2,1.5,3.9,3.9])
paragraph(D,'每个固定压缩包执行首次调用和9次重复调用，表中中位数取重复调用。每轮新建工具进程，但没有清空操作系统缓存，因此不称为严格冷缓存测试。名义输入数量不等于识别组件数量，Node.js的25条输入仍识别为5组件；原始归档摘要见benchmark-fixtures/manifest.json。')
paragraph(D,'阶段耗时不包含排队、ZIP解压、数据库导入及链确认，官方Schema校验单独记录于schema-corpus.json。60对共120份文档全部符合内置官方Schema。部分工具测试与身份、读取测试时间重叠，因此不将结果描述为完全无干扰的硬件极限。样本是受控库存和JAR集合，不是完整生产软件规模。')
heading(D,'4.3 内存观察与漏洞目录',2)
cli=json.loads((E/'cli-and-memory.json').read_text())
paragraph(D,f"一次CLI分析中，每0.1秒采样Java、MySQL、五节点及其工具子进程的RSS，{cli['memory']['samples']}个样本的合计峰值为{cli['memory']['peakAggregateRssMiB']:.0f}MiB。共享页可能重复计入，采样也可能漏过短暂峰值；该值不能推广为所有工作负载的内存上限。")
snapshot_paragraph=paragraph(D,'漏洞目录实测来源编号组合1,096,291、变体1,189,955、严格去重CVE429,815。快照构建日期为2026-11-20，摘要为1b6708e58b0e8b687d3a2e6b701192fd6241c8e3e7d1462819b118e860133fe2。来源编号与CVE不是同一统计口径。')
snapshot_paragraph.paragraph_format.keep_together=True
heading(D,'5 故障与一致性测试')
recovery=json.loads((E/'recovery.json').read_text())
for x in recovery['cases']:
    if 'sameTransactionHash' in x:
        paragraph(D,'回执投影丢失：在已成功的发布操作上受控重置本地命令及投影，随后中断并重启应用。恢复后沿用原交易 '+x['sameTransactionHash']+'，事件数量保持'+str(x['eventCountBefore'])+'条，未新建重复交易。')
    else:
        paragraph(D,f"扫描中断：在任务RUNNING时终止实际Java进程，再使用交付脚本重启本机服务。任务在{ x['recoveredAfterSeconds'] }秒内恢复，attempts与fence均达到{x['state']['fence']}，最终为SUCCEEDED。该时间包括重启与租约等待，不是扫描引擎耗时。")
table(D,['故障情形','观察与结果'],[['暂停1个节点','其余4节点仍确认新身份'],['暂停2个节点','3节点在15秒观察期内未确认，业务保持PENDING'],['恢复2个节点','同一待确认操作成功，不另建业务编号'],['暂停全部节点','验证返回UNKNOWN，未返回有效'],['恢复全部节点','历史发布重新可核验']],[4.7,11.3])
paragraph(D,'以上通过SIGSTOP/SIGCONT控制进程，测试脚本在finally中恢复节点。五节点都位于同一主机，结果仅证明当前网络配置的进程级故障表现。事件重放另行测试：重放前后事件均为22条，22条唯一，游标从已处理高度183推进至184。这个数字是该次演练快照，非系统此后总事件数。')
heading(D,'6 冷备份与恢复')
b=json.loads((E/'backup-restore.json').read_text())
paragraph(D,f"停止所有本项目服务后，备份{b['backupFiles']}个文件、{b['backupBytes']:,}字节，逐文件计算摘要并恢复到新目录。停止至重启验证耗时{b['elapsedSeconds']}秒；原runtime保留在私有备份目录。恢复后的创世摘要、主密钥摘要、业务数量与历史发布验证一致，读取到5个共识成员。")
paragraph(D,'该演练验证了一次完整冷恢复，未建立自动每日备份机制，因此不宣称达到自动24小时RPO。源码交付包不含runtime和私有备份；新环境需初始化自己的账户、链和漏洞库。')
heading(D,'7 界面与交付检查')
ui=E/'ui-acceptance.json'
if ui.exists():
    data=json.loads(ui.read_text());table(D,['检查','结果'],[[x['case'],x['result']] for x in data['cases']],[12,4])
else:
    paragraph(D,'最终界面检查结果由docs/evidence/ui-acceptance.json单独记录，并在完成后重新生成本报告。')
paragraph(D,'校验源码构建、前端类型检查、JAR摘要、ZIP成员和秘密排除清单。运行包使用固定工具版本及下载摘要。当前验收针对这台Mac和已安装基础运行环境；没有把当前环境启动成功写成所有操作系统上的全新安装认证。')
paragraph(D,'交付前更新Vue、Vite与ECharts，并固定编译依赖tmp0.2.7；两组npm audit已知问题均为0，合约编译产物摘要保持一致。详情见dependency-audit.json；该检查不涵盖Java和原生依赖，也不等同安全审计。')
heading(D,'8 缺陷修复与剩余限制')
table(D,['发现的问题','修复与复验'],[['默认接口方法绕过事务注解','在实际重载上强制已有事务，数据库回滚测试通过'],['构建替换正在运行的JAR','启动使用按摘要命名的运行副本，重启流程通过'],['重复漏洞编号丢失变体','来源编号聚合保留变体，适配测试通过'],['事件地址格式影响匹配','规范化0x地址并回放验证'],['恢复仅按操作编号确认','增加载荷及账户核对，静态与动态ABI真实链测试通过'],['启动监督器与单独重启冲突','统一重启所属本机服务，实际进程恢复再次通过']],[6,10])
paragraph(D,'剩余限制包括：单机共同故障域、托管密钥信任、无跨源语义漏洞合并、无通用独立链验证器、旧容量和文件上限未全面验收。没有外部渗透测试、正式安全审计或长期稳定性验证。')
heading(D,'9 测试结论与复现')
paragraph(D,'在记录的输入、机器和版本范围内，课程核心流程、权限隔离、身份生命周期、双生态分析、独立审核、签名发布、文件核验、可恢复任务和备份恢复均通过。结果支持本机课程演示与代码评阅；不支持“无漏洞”“生产可用”或“全部比赛指标通过”的结论。')
paragraph(D,'常规复现先运行scripts/build.sh，再按README的顺序运行HTTP与CLI测试。chain标签测试需要五节点已启动，database标签需避免应用工作线程竞争，故障脚本会暂停或重启本项目服务，运行前保存正在编辑的表单。性能样本及日志解释均随项目交付。')
references(D,['R1','R3','R4','R5','R6','R11','R12'])
results.append(save(D,'链证_项目测试报告_V2.0.docx'))
(OUT/'build-manifest.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
print(json.dumps(results,ensure_ascii=False,indent=2))
