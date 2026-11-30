"""Build the additive course report from measured evidence; preserves V2.0 reports."""
from pathlib import Path
import json, statistics
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT

ROOT=Path(__file__).resolve().parents[2]
E=ROOT/'docs/evidence'
perf=json.loads((E/'real-project-performance.json').read_text())
recovery=json.loads((E/'dual-chain-recovery.json').read_text())
flow=json.loads((E/'dual-chain-flow.json').read_text())
unit=json.loads((E/'dual-chain-java-tests.json').read_text())
assert perf['sequentialPass'] and perf['concurrentAnalysisPass'] and recovery['result']=='PASS'
assert all(int(x['failures'])==0 and int(x['errors'])==0 for x in unit['suites'])

d=Document();section=d.sections[0]
section.page_width=Inches(8.5);section.page_height=Inches(11)
section.top_margin=Cm(2);section.bottom_margin=Cm(2)
section.left_margin=Cm(2.3);section.right_margin=Cm(2.3)
for name in ['Normal','Title','Subtitle','Heading 1','Heading 2']:
 st=d.styles[name];st.font.name='Arial';st.font.size=Pt(11);st.font.color.rgb=RGBColor(0,0,0)
 st._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Songti SC')
 for b in st._element.xpath('.//w:pBdr'):b.getparent().remove(b)
d.styles['Normal'].paragraph_format.line_spacing=1.12
d.styles['Normal'].paragraph_format.space_after=Pt(6)
for name,size in [('Title',21),('Heading 1',15),('Heading 2',12)]:
 d.styles[name].font.size=Pt(size);d.styles[name].font.bold=True
 d.styles[name].paragraph_format.space_before=Pt(9)
 d.styles[name].paragraph_format.space_after=Pt(7)
footer=section.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),'PAGE');footer._p.append(f)

def p(t):
 x=d.add_paragraph(t);x.paragraph_format.widow_control=True;return x
def h(t):return d.add_heading(t,1)
def page():d.add_page_break()
def table(headers,rows,widths):
 t=d.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
 for c,w in zip(t.columns,widths):c.width=Cm(w)
 for c,w,v in zip(t.rows[0].cells,widths,headers):c.width=Cm(w);c.text=v
 rep=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(rep)
 for row in rows:
  cells=t.add_row().cells
  for c,w,v in zip(cells,widths,row):c.width=Cm(w);c.text=str(v)
 for i,row in enumerate(t.rows):
  row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
  for j,c in enumerate(row.cells):
   c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER;pr=c._tc.get_or_add_tcPr()
   border=OxmlElement('w:tcBorders')
   for side in ['top','left','bottom','right']:
    el=OxmlElement('w:'+side);el.set(qn('w:val'),'single');el.set(qn('w:sz'),'4');el.set(qn('w:color'),'D9D9D9');border.append(el)
   pr.append(border);margin=OxmlElement('w:tcMar')
   for side in ['top','left','bottom','right']:
    el=OxmlElement('w:'+side);el.set(qn('w:w'),'85');el.set(qn('w:type'),'dxa');margin.append(el)
   pr.append(margin)
   if i==0:
    shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'EAEAEA');pr.append(shade)
   for para in c.paragraphs:
    para.paragraph_format.space_after=Pt(1);para.paragraph_format.space_before=Pt(1)
    if j>0 and widths[j]<3:para.alignment=WD_ALIGN_PARAGRAPH.CENTER
    for run in para.runs:run.font.size=Pt(10);run.bold=(i==0)
 spacer=d.add_paragraph();spacer.paragraph_format.line_spacing=Pt(3);spacer.paragraph_format.space_after=Pt(3)

d.add_paragraph('链证双链实现与验收补充报告','Title')
p('本科课程项目  2026年11月23日  V2双链修正版')
p('本报告记录软件可信标识系统的本次修正与验收。身份生命周期迁至Hyperledger Fabric，FISCO BCOS保留存证、审核及发布功能；DID解析字段已修正，并以四个明确版本的真实项目补充完整操作耗时测试。本报告与原V2.0课程文档配套，替代其中关于身份账本及本次性能指标的旧描述。')
h('一 任务范围与实现结果')
p('项目依据2025年第十六届中国大学生服务外包创新创业大赛A13软件可信标识题目开展。当前应用完成软件登记、DID管理、SBOM生成、漏洞分析、证据存储、独立审核、签名发布与文件核验。此次不制作比赛介绍PPT及演示视频。')
table(['层次','职责与本次变化'],[
 ['Vue本机界面','数字身份详情显示Fabric通道及交易号；联盟链页面分别展示两套链。'],
 ['Spring Boot业务层','按组织与所有权授权；MySQL保存业务投影、任务租约和待提交命令。'],
 ['双链适配层','Fabric为身份权威账本；成功提交后更新FISCO镜像，双方确认才写回业务状态。'],
 ['Fabric身份网络','5个Raft排序节点、2个组织各1个记账节点，Org1和Org2共同背书。'],
 ['FISCO业务网络','5个PBFT验证节点；组织角色、身份镜像、扫描审核、发布撤销四份合约。'],
 ['链下证据与分析','摘要寻址文件、Syft、Grype、本地漏洞库及官方SBOM Schema校验。'],
],[3.4,13.5])
p('两套网络均在当前Mac本机运行。Fabric的5个排序节点参加排序共识，两个记账节点负责背书与提交，不能混写成7个共识节点。FISCO的5个验证节点属于另一套网络。')

page();h('二 DID解析与身份迁移')
p('按照W3C DID Core第7.1节修正解析结果。成功响应中的versionId由数值改为十进制ASCII字符串，例如由1改为"1"。deactivated始终为布尔值；resolve返回抽象数据模型，不在成功的解析元数据中输出contentType。')
table(['场景','现在的响应或处理'],[
 ['非法DID或DID URL','返回invalidDid，不查询数据库或链。'],
 ['不支持的方法','返回methodNotSupported。'],
 ['未知身份及其他组织身份','统一notFound，避免泄露其他组织记录的存在。'],
 ['尚未确认的身份','不返回未上链文档。'],
 ['链不可达或文档不一致','返回internalError；文档为null，文档元数据为空对象。'],
 ['正常解析','核对两链状态、文档摘要、主体id及修订号后，返回字符串versionId。'],
 ['停用身份','保留历史文档，deactivated为true；拒绝后续变更和新发布。'],
],[4.3,12.6])
p('新DID使用Fabric创世块摘要和identity命名空间。旧DID保持原编号，包括原FISCO网络指纹与group0段；迁移时逐项核对当前状态、全部历史文档摘要和历史密钥，再导入Fabric。已有Fabric记录不被迁移覆盖，导入来源及Fabric交易号可查询。')
p('链码通过Fabric客户端证书识别操作者，校验所有者、当前版本及停用状态。密钥轮换需同时验证旧密钥与新密钥的证明，并绑定网络和镜像合约，防止证明被挪用于其他网络。历史发布按历史文档与密钥验证，不因正常轮换而失效。')
p('本次19项DID解析单元用例及真实接口检查覆盖上述修正。公开的方法约定在docs/did-profile.json，精确响应类型在OpenAPI。该结论针对当前自定义方法的数据模型和解析约定，不等于W3C官方认证或通用解析器互操作验收。')

page();h('三 性能测试输入与计时方法')
p('测试机器为Apple M5、16 GiB内存、macOS 26.6.2。两条链、MySQL及应用同时在本机运行。Syft 1.57.2与Grype 0.122.1读取固定漏洞库快照，包含1,096,291条来源与编号记录、429,815个严格CVE编号。数据库下载与初始化属于部署准备，不混入每次操作耗时。')
table(['真实项目与版本','ZIP大小 MiB','文件数','SBOM条目'],[
 [x['name']+' '+x['version'],f"{x['archiveBytes']/1048576:.2f}",x['files'],x['iterations'][0]['analysis']['components']] for x in perf['projects']
],[7.2,3,2.6,4.1])
p('Maven与Ant使用官方完整二进制发行包。Juice Shop与NodeBB使用官方标签完整源码；因为原始包未包含依赖锁文件，另用原package manifest生成固定锁文件后加入测试包。NodeBB根package.json从原install/package.json复制。解析依赖时禁用安装脚本，没有启动这些应用，也没有把生成的锁文件冒称为官方原件。')
p('原始URL、SHA256、ZIP字节数、展开字节数、文件数量、补入文件摘要与准备方式保存在tests/real-projects/manifest.json。随工程保留固定锁文件；复现使用这些文件，不按最新依赖重新生成。SBOM条目数为工具实际输出的组件记录数，不直接等于人工核对后的唯一第三方库数量。')
table(['指标','开始与结束边界'],[
 ['身份签发','HTTP创建请求开始，到HTTP观察到ACTIVE；包括Fabric提交、FISCO镜像确认及约0.2秒轮询间隔。'],
 ['SBOM生成','完整CLI进程启动至退出；包含ZIP校验与解压、Syft、两种Schema校验和文件写出。'],
 ['分析与报告','HTTP上传开始，经排队、解压、SBOM、漏洞匹配、入库及FISCO确认，到三份最终JSON下载并校验摘要。'],
],[3.2,13.7])
p('每个项目串行测量3轮，包含首轮，未清空操作系统缓存；另同时提交4个独立分析请求。表中最大值仅为本次样本最大值，不能解释为任意软件规模下的上界。')

page();h('四 测量结果与故障恢复')
table(['项目','身份秒','SBOM最大秒','完整分析最大秒'],[
 [x['name'],f"{x['identity']['seconds']:.4f}",f"{max(y['fullSbomSeconds'] for y in x['iterations']):.4f}",f"{max(y['analysis']['fullAnalysisSeconds'] for y in x['iterations']):.4f}"] for x in perf['projects']
],[5.4,3,3.8,4.7])
p('四个项目均满足本次验收条件下的身份签发少于10秒、SBOM生成少于30秒、分析与报告少于300秒。4个并发请求的身份签发最长为'+f"{max(x['identitySeconds'] for x in perf['concurrent']):.4f}"+'秒，完整分析最长为'+f"{max(x['analysis']['fullAnalysisSeconds'] for x in perf['concurrent']):.4f}"+'秒。完整12轮结果、阶段耗时及下载摘要见real-project-performance.json。')
table(['检查层次','本次实际结果'],[
 ['Java默认测试','50项通过，其中DID解析19项、双链协调6项；其余包含架构、文件与Schema约束。'],
 ['Fabric链码','9项通过，覆盖创建、历史、权限、幂等、旧版本、停用、双密钥轮换与配置保护。'],
 ['真实双链HTTP流程','10项通过，包括迁移、新建、更新、轮换、旧发布验证和停用状态。'],
 ['真实项目性能','4项目各3轮SBOM及完整分析；4个并发分析请求通过。'],
 ['部分提交恢复','暂停本项目两个FISCO验证节点，Fabric提交后HTTP保持PENDING；恢复后完成镜像同步。'],
],[4.4,12.5])
p('恢复测试在Fabric已提交但FISCO未确认时读取到PENDING，未把部分提交误报为成功。恢复节点后约'+f"{recovery['recoverySeconds']:.4f}"+'秒观察到ACTIVE；Fabric交易号与revision均未重复生成。此数包含恢复后的观察过程，只代表本次暂停节点实验，不代表独立物理机灾难恢复。')
p('双链协调采用受信任的应用中继与最终一致性。操作编号、操作者及载荷摘要用于核查重试，避免重复修改；两链冲突时停止成功解析或发布。该设计不提供跨链原子提交，也未宣称实现无需信任的跨链证明。')

page();h('五 运行维护与证据索引')
p('双击启动链证.command，访问http://127.0.0.1:4192/。预构建包可在Apple芯片Mac运行，基础依赖为Java 21、MySQL 8.4和Python。首次运行下载固定原生工具并核验摘要；源码重建另需Node.js、Maven和Go 1.26.4以上。旧数据不清空，缺失原密钥或网络指纹变化时拒绝替换网络。')
p('联调时发现过首次启动排序选举尚未就绪，以及FISCO SDK原生TLS崩溃。已对首次Fabric配置提交与迁移读取加入有限重试；已有配置仅查询校验。本机FISCO SDK改用单个TLS回调线程并串行协调RPC入口。修正后通过持续完整分析和部分提交恢复测试；尚不能据此断言上游原生库所有场景均已解决。')
p('备份必须在本项目全部服务停止后执行。冷备份范围新增runtime/fabric，包含账本、MSP、客户端证书及私钥，并与原FISCO账本、MySQL、对象文件和主密钥共同保存。恢复只允许新目录；本次验证了运行中的部分提交恢复，新增双链冷备份的完整恢复演练不在本次结果中冒充已验收。')
table(['文件或脚本','用途'],[
 ['docs/evidence/dual-chain-flow.json','真实双链生命周期断言与交易记录。'],
 ['docs/evidence/dual-chain-recovery.json','Fabric部分提交后FISCO镜像恢复的前后记录。'],
 ['docs/evidence/real-project-performance.json','输入条件、12轮串行结果、4个并发请求与原始耗时。'],
 ['tests/prepare_real_projects.py','下载固定原件并校验；添加随包保存的锁文件。'],
 ['tests/real_project_benchmark.py','执行完整性能测试；测试失败保留失败状态。'],
 ['tests/dual_chain_flow.py 及 dual_chain_fault.py','分别复现业务流程与短暂节点暂停测试。'],
],[8.2,8.7])
p('源码包包含本次实现和测试，不包含真实账户密码、运行数据库、节点私钥或本机私有备份。原四份课程文档及图纸保留为V2.0基线，涉及本次变更的内容以本补充报告为准。比赛PPT与视频未在此次范围内。')
p('规范来源：W3C DID Core 7.1，https://www.w3.org/TR/did/ 。原生Fabric部署参考：hyperledger/fabric-samples中的test-network-nano-bash；Gateway参考asset-transfer-basic/application-gateway-go。业务链码和双链协调由本工程实现，开源依赖及借鉴边界见NOTICE.md。')
d.core_properties.title='链证双链实现与验收补充报告'
d.core_properties.subject='DID修正 双链实现 真实项目性能与恢复验收'
d.core_properties.author='链证课程项目'
out=ROOT/'docs/course/链证_双链实现与验收补充报告_20261123.docx'
d.save(out);print(out)
