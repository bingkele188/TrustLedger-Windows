from pathlib import Path
from xml.etree import ElementTree as E
import html, json

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / "docs/architecture"
OUT.mkdir(parents=True, exist_ok=True)
FILL = "#E7F3FF"
STROKE = "#B8CDDF"
INK = "#07558F"
LINE = "#72889B"
mx = E.Element("mxfile", host="app.diagrams.net", version="31.4.4")
PAGES = []


class Page:
    def __init__(self, name, pid, w, h):
        self.diagram = E.SubElement(mx, "diagram", name=name, id=pid)
        model = E.SubElement(
            self.diagram,
            "mxGraphModel",
            dx=str(w),
            dy=str(h),
            grid="1",
            gridSize="10",
            page="1",
            pageScale="1",
            pageWidth=str(w),
            pageHeight=str(h),
            background="#FFFFFF",
        )
        self.root = E.SubElement(model, "root")
        E.SubElement(self.root, "mxCell", id="0")
        E.SubElement(self.root, "mxCell", id="1", parent="0")
        self.coords = {}
        self.edges = []
        self.n = 0
        PAGES.append(self)

    def cell(self, ident, label, x, y, w, h, parent="1", style="", kind="box"):
        gx, gy = x, y
        if parent != "1":
            px, py, _, _ = self.coords[parent]
            x -= px
            y -= py
        st = f"rounded=1;arcSize=10;whiteSpace=wrap;html=1;fontFamily=Arial;fontSize=22;fontColor={INK};fillColor={FILL};strokeColor={STROKE};strokeWidth=1.6;spacing=12;"
        if kind == "text":
            st = "text;html=1;whiteSpace=wrap;fillColor=none;strokeColor=none;align=left;verticalAlign=middle;fontFamily=Arial;fontSize=20;fontColor=#31495D;"
        elif kind == "group":
            st = "swimlane;horizontal=1;startSize=48;collapsible=0;container=1;pointerEvents=0;html=1;rounded=0;fillColor=#F4F8FC;swimlaneFillColor=#FFFFFF;strokeColor=#CFDCE8;fontFamily=Arial;fontSize=24;fontStyle=1;fontColor=#3B5368;"
        elif kind == "db":
            st += "shape=cylinder3;size=20;boundedLbl=1;backgroundOutline=1;"
        c = E.SubElement(
            self.root,
            "mxCell",
            id=ident,
            value=label,
            style=st + style,
            vertex="1",
            parent=parent,
        )
        E.SubElement(
            c,
            "mxGeometry",
            x=str(x),
            y=str(y),
            width=str(w),
            height=str(h),
            attrib={"as": "geometry"},
        )
        self.coords[ident] = (gx, gy, w, h)
        return ident

    def text(self, ident, label, x, y, w, h, size=20):
        return self.cell(
            ident, label, x, y, w, h, kind="text", style=f"fontSize={size};"
        )

    def edge(
        self,
        s,
        t,
        label="",
        ports=(0.5, 1, 0.5, 0),
        points=(),
        dash=False,
        both=False,
        labelpos=0,
    ):
        self.n += 1
        ex, ey, ix, iy = ports
        st = f"edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;html=1;endArrow=blockThin;endFill=1;strokeWidth=2;fontFamily=Arial;fontSize=18;fontColor=#3E586F;strokeColor={LINE};labelBackgroundColor=#FFFFFF;exitX={ex};exitY={ey};entryX={ix};entryY={iy};exitPerimeter=0;entryPerimeter=0;"
        if dash:
            st += "dashed=1;dashPattern=6 4;"
        if both:
            st += "startArrow=blockThin;startFill=1;"
        c = E.SubElement(
            self.root,
            "mxCell",
            id=f"edge-{self.n}",
            value=label,
            style=st,
            edge="1",
            parent="1",
            source=s,
            target=t,
        )
        g = E.SubElement(
            c, "mxGeometry", relative="1", x=str(labelpos), attrib={"as": "geometry"}
        )
        if points:
            ar = E.SubElement(g, "Array", attrib={"as": "points"})
            for x, y in points:
                E.SubElement(ar, "mxPoint", x=str(x), y=str(y))
        self.edges.append((s, t, label))
        return c

    def line(self, ident, x1, y1, x2, y2, label="", dash=False, arrow=True, color=LINE):
        st = f'html=1;strokeWidth=2;strokeColor={color};fontFamily=Arial;fontSize=18;fontColor=#31495D;labelBackgroundColor=#FFFFFF;endArrow={"blockThin" if arrow else "none"};endFill=1;'
        if dash:
            st += "dashed=1;dashPattern=6 4;"
        c = E.SubElement(
            self.root, "mxCell", id=ident, value=label, style=st, edge="1", parent="1"
        )
        g = E.SubElement(c, "mxGeometry", relative="1", attrib={"as": "geometry"})
        E.SubElement(g, "mxPoint", x=str(x1), y=str(y1), attrib={"as": "sourcePoint"})
        E.SubElement(g, "mxPoint", x=str(x2), y=str(y2), attrib={"as": "targetPoint"})
        return c


def title(p, main, sub, width):
    p.text("title", f"<b>{main}</b>", 60, 20, width - 120, 60, 34)
    p.text("subtitle", sub, 60, 85, width - 120, 45, 20)


def label(head, *lines):
    return (
        '<div style="line-height:1.3"><b>'
        + html.escape(head)
        + "</b><br>"
        + "<br>".join(html.escape(s) for s in lines)
        + "</div>"
    )


# View 1: fourteen runtime components plus the browser; details remain editable.
p = Page("01 系统实现架构", "runtime-v21", 2000, 2080)
title(
    p,
    "链证 · 系统实现架构",
    "V2.0 已实现架构｜本机验收版本｜框表示组件职责，箭头表示请求、返回或数据访问",
    2000,
)
p.cell(
    "browser",
    label(
        "浏览器：Vue 3 管理界面",
        "发布者／审核者／管理员／只读用户",
        "身份 · 软件版本 · SBOM · 漏洞 · 扫描 · 发布 · 验证",
    ),
    630,
    150,
    700,
    150,
)
p.cell(
    "backend",
    "本机 Spring Boot 应用（内嵌 Web 容器）",
    120,
    350,
    1760,
    1260,
    kind="group",
    style="align=left;spacingLeft=20;",
)
p.cell(
    "security",
    label("Spring Security 过滤链", "会话认证 · CSRF · 安全响应头"),
    630,
    430,
    700,
    110,
    parent="backend",
)
p.cell(
    "session",
    label(
        "HttpSession / SecurityContext",
        "登录身份 · 角色 · 组织上下文",
        "HttpOnly Cookie 保存会话标识",
    ),
    1430,
    430,
    390,
    110,
    parent="backend",
    style="fontSize=20;",
)
p.cell(
    "controller",
    label("REST Controller + DTO", "参数校验 · 文件上传 · 状态查询 · 统一错误响应"),
    630,
    660,
    700,
    110,
    parent="backend",
)
p.cell(
    "application",
    label(
        "Application：业务用例与事务编排",
        "身份生命周期｜软件与版本管理",
        "SBOM 生成｜漏洞库与扫描管理",
        "证据审核｜签名发布｜可信验证",
    ),
    630,
    890,
    700,
    200,
    parent="backend",
)
p.cell(
    "domain",
    label(
        "Domain：基础规则与值对象",
        "Actor 权限与所有权检查",
        "摘要、错误与组件归一化",
        "状态编排位于应用服务",
        "不依赖 HTTP / SQL / SDK",
    ),
    180,
    890,
    350,
    200,
    parent="backend",
    style="fontSize=21;",
)
p.cell(
    "repo",
    label("Repository / MyBatis", "查询、持久化与本地事务", "业务对象 ↔ 数据记录"),
    630,
    1270,
    320,
    130,
    parent="backend",
    style="fontSize=20;",
)
p.cell(
    "storage",
    label("Artifacts / 内容寻址存储", "文件引用与摘要校验", "临时写入 → 原子移动"),
    1010,
    1270,
    320,
    130,
    parent="backend",
    style="fontSize=20;",
)
p.cell(
    "worker",
    label("持久化分析执行器", "领取任务 · 租约 · 心跳", "有限重试 · 代次隔离"),
    180,
    1270,
    350,
    130,
    parent="backend",
    style="fontSize=20;",
)
p.cell(
    "chain",
    label("区块链应用模块", "命令登记 · 后台提交", "回执处理 · 事件补扫"),
    1430,
    1270,
    390,
    130,
    parent="backend",
    style="fontSize=20;",
)
p.cell(
    "gateway",
    label("FiscoBlockchain / Java SDK", "签名后发交易 · 查回执 · 读事件"),
    1430,
    1480,
    390,
    100,
    parent="backend",
    style="fontSize=20;",
)
p.cell(
    "tools",
    label("Syft / Grype 子进程", "生成 SPDX / CycloneDX", "漏洞匹配 · 固定库快照"),
    180,
    1760,
    350,
    150,
    style="fontSize=21;",
)
p.cell(
    "mysql",
    label(
        "MySQL 数据库",
        "用户、组织、身份、版本",
        "任务、漏洞、审核、发布",
        "链命令、回执、事件游标",
    ),
    630,
    1760,
    320,
    170,
    kind="db",
    style="fontSize=20;",
)
p.cell(
    "files",
    label("本机文件目录", "软件原包 · DID 文档", "SBOM · 报告 · 漏洞快照"),
    1010,
    1760,
    320,
    150,
    style="fontSize=21;",
)
p.cell(
    "fisco",
    label("FISCO BCOS 联盟链", "组织／身份／证据／发布合约", "本机 5 个共识节点"),
    1430,
    1760,
    390,
    150,
    style="fontSize=21;",
)

p.edge("browser", "security", "HTTP /api<br>JSON / 文件", ports=(0.35, 1, 0.35, 0))
p.edge(
    "security",
    "browser",
    "JSON / 状态码<br>前端渲染",
    ports=(0.7, 0, 0.7, 1),
    dash=True,
)
p.edge("security", "session", "会话访问", ports=(1, 0.5, 0, 0.5), both=True)
p.edge("security", "controller", "通过认证与访问检查")
p.edge("controller", "application", "DTO → 业务用例", ports=(0.32, 1, 0.32, 0))
p.edge(
    "application",
    "controller",
    "结果 DTO / 任务编号",
    ports=(0.75, 0, 0.75, 1),
    dash=True,
)
p.edge("application", "domain", "校验规则", ports=(0, 0.5, 1, 0.5), both=True)
p.edge(
    "application", "repo", "读写业务数据<br>登记任务与链命令", ports=(0.23, 1, 0.5, 0)
)
p.edge("application", "storage", "保存／读取文件引用", ports=(0.77, 1, 0.5, 0))
p.edge(
    "worker",
    "application",
    "后台编排分析用例",
    ports=(0.5, 0, 0.1, 1),
    points=[(355, 1180), (700, 1180)],
    dash=True,
)
p.edge("worker", "repo", "领取任务<br>写进度", ports=(1, 0.5, 0, 0.5))
p.edge("worker", "tools", "受限子进程调用<br>读取退出码与结果", both=True)
p.edge("repo", "mysql", "SQL / 本地事务", both=True)
p.edge("storage", "files", "文件读写 / 摘要校验", both=True)
p.edge(
    "chain",
    "repo",
    "经 Repository 访问命令、回执和游标",
    ports=(0.2, 0, 0.9, 0),
    points=[(1508, 1210), (918, 1210)],
    dash=True,
    labelpos=-0.3,
)
p.edge("chain", "gateway", "发送交易／处理结果", both=True)
p.edge("gateway", "fisco", "节点 RPC / 交易回执 / 合约事件", both=True)
p.text(
    "requestnote",
    "页面只经 API 访问业务；扫描与上链返回任务编号后在后台继续执行。",
    180,
    1980,
    1640,
    35,
    21,
)
p.text(
    "boundnote",
    "实线：请求／访问　虚线：返回／后台协调　｜　详细分析流程见第 2 页，签名与链上确认见第 3 页。",
    180,
    2020,
    1640,
    35,
    19,
)


def sequence(name, pid, heading, sub, actors, steps, notes):
    # All lifeline columns and message rows are placed algorithmically.
    width = 2180
    xstart = 200
    pitch = 350
    top = 170
    headh = 105
    first = 345
    gap = 91
    height = first + gap * len(steps) + 200
    p = Page(name, pid, width, height)
    title(p, heading, sub, width)
    xs = {}
    bottom = first + gap * (len(steps) - 1) + 60
    for i, (aid, head, body) in enumerate(actors):
        x = xstart + pitch * i
        xs[aid] = x
        p.cell(aid, label(head, *body), x - 145, top, 290, headh, style="fontSize=20;")
        p.line(
            "life-" + aid,
            x,
            top + headh,
            x,
            bottom,
            dash=True,
            arrow=False,
            color="#C1CFDB",
        )
    for i, (src, dst, text, ret) in enumerate(steps):
        y = first + gap * i
        p.line("msg-" + str(i + 1), xs[src], y, xs[dst], y, dash=ret)
        lo = min(xs[src], xs[dst])
        span = abs(xs[dst] - xs[src])
        p.cell(
            "msg-label-" + str(i + 1),
            f"{i+1:02d}  {html.escape(text)}",
            lo + 8,
            y - 70,
            span - 16,
            66,
            kind="text",
            style="align=center;fontSize=18;",
        )
    for i, note in enumerate(notes):
        p.text("note-" + str(i), note, 60, bottom + 25 + 38 * i, width - 120, 36, 20)
    return p


sequence(
    "02 上传与扫描流程",
    "analysis-v21",
    "链证 · 上传与扫描流程",
    "V2.0 已实现流程｜从上到下阅读｜实线为调用，虚线为返回｜每次扫描固定工具版本与漏洞库快照",
    [
        ("ui", "Vue 前端", ["上传与任务页面"]),
        ("api", "API + 业务服务", ["鉴权、校验、事务编排"]),
        ("db", "MySQL", ["业务记录、持久化任务"]),
        ("worker", "任务执行器", ["租约、心跳、恢复"]),
        ("tools", "Syft / Grype", ["SBOM 与漏洞匹配"]),
        ("store", "Artifacts / 内容寻址存储", ["原包、快照、报告"]),
    ],
    [
        ("ui", "api", "上传软件包与版本信息", False),
        ("api", "store", "校验文件；保存原包、计算摘要；取得文件引用", False),
        ("api", "db", "同一事务写版本、文件引用与 QUEUED 任务", False),
        ("api", "ui", "HTTP 200 + runId / jobId；页面显示排队状态", True),
        ("worker", "db", "短事务领取任务；记录租约、心跳与执行代次", False),
        ("worker", "store", "读取原包；固定本次使用的漏洞库快照", False),
        ("worker", "tools", "生成两种 SBOM 与匹配报告；完成前校验官方 Schema", False),
        ("tools", "worker", "退出码、SBOM、漏洞匹配结果与工具版本", True),
        ("worker", "store", "保存 SBOM、报告与摘要清单", False),
        ("worker", "db", "核对租约代次；同事务写分析、发现项与存证命令", False),
        ("ui", "api", "GET /api/analyses/{runId}（可重复查询）", False),
        ("api", "db", "按组织、任务归属读取状态与结果", False),
        ("api", "ui", "返回实际状态与报告；前端展示表格和图表", True),
    ],
    [
        "恢复：进程重启后重新领取租约过期的任务；旧执行者不得覆盖新执行代次的结果。",
        "失败：记录原因与阶段，有限重试；库不可用或工具失败不会被表示成“未发现漏洞”。",
        "文件与数据库分别提交；本版保留孤立文件供人工处理。链上证据经独立审核后才可发布。",
    ],
)

sequence(
    "03 存证与发布确认",
    "chain-v21",
    "链证 · 存证与发布确认流程",
    "V2.0 已实现流程｜本地事务与联盟链通过可恢复流程衔接｜接口接收成功不等于已经上链",
    [
        ("ui", "Vue 前端", ["发布者／审核者"]),
        ("app", "发布业务服务", ["权限、规则、发布意图"]),
        ("db", "MySQL", ["chain_commands / 状态"]),
        ("signer", "KeyVault", ["加密密钥存储、签名"]),
        ("runner", "链后台任务", ["执行器 + Java SDK", "回执处理 + 事件补扫"]),
        ("ledger", "FISCO BCOS", ["业务合约与 5 节点"]),
    ],
    [
        ("ui", "app", "提交已审核版本的发布请求", False),
        ("app", "signer", "按用户权限请求发布意图签名：证据摘要、nonce、有效期", False),
        ("signer", "app", "返回签名；私钥不返回页面", True),
        ("app", "db", "同一事务保存待确认业务状态与待上链命令", False),
        ("app", "ui", "HTTP 200 + 发布记录；状态为 PENDING", True),
        ("runner", "db", "领取命令；沿用 operationId；保存尝试次数和租约代次", False),
        ("runner", "signer", "使用操作者独立链账户完成交易签名", False),
        ("runner", "ledger", "提交操作；合约校验授权、签名、状态与幂等标识", False),
        ("ledger", "runner", "回执：交易状态、业务结果、交易哈希及区块号", True),
        ("runner", "db", "成功回执后投影 CONFIRMED；不明结果进入 UNKNOWN", False),
        ("runner", "ledger", "超时按 operationId 核查；按持久化游标补扫事件", False),
        ("ledger", "runner", "已执行操作及指定区块范围内的合约事件", True),
        ("runner", "db", "幂等写事件、更新业务状态；完成区块范围后推进游标", False),
        ("ui", "app", "查询发布记录或平台中的链命令状态", False),
        ("app", "db", "读取本地确认状态及可追溯的链上回执", False),
        ("app", "ui", "显示待确认／已确认／失败／需核查，以及交易证据", True),
    ],
    [
        "链上合约：组织权限、身份生命周期、扫描证据、软件发布；每项操作同时检查其业务返回结果。",
        "密钥：发布意图签名与链交易签名分开建模；轮换保留历史公钥，托管服务及本机管理员处于信任边界内。",
        "一致性：重复操作沿用同一 operationId；回执丢失可核查补齐；5 个本机节点不代表 5 个独立机构。",
    ],
)

p = Page("04 课程报告总览", "overview-v20", 1200, 960)
p.text("title", "<b>链证 V2.0 模块化单体与链上存证</b>", 40, 15, 1120, 60, 34)
p.cell(
    "browser",
    label("Vue 3 浏览器界面", "九个业务页面 · 本机端口 4192"),
    400,
    110,
    400,
    110,
    style="fontSize=26;",
)
p.cell(
    "api",
    label("Spring Security 与 REST API", "会话认证 · CSRF · 请求校验"),
    400,
    290,
    400,
    110,
    style="fontSize=26;",
)
p.cell(
    "usecase",
    label("八个业务模块与 platform 支撑", "应用服务编排事务；端口隔离外部依赖"),
    300,
    470,
    600,
    110,
    style="fontSize=26;",
)
p.cell(
    "tools",
    label("Syft 与 Grype", "真实清单与漏洞分析", "官方 Schema 校验"),
    40,
    690,
    320,
    130,
    style="fontSize=25;",
)
p.cell(
    "database",
    label("MySQL 与本机文件", "持久化任务 · 事件游标", "内容摘要 · 快照 · 加密密钥"),
    440,
    690,
    320,
    130,
    style="fontSize=25;",
)
p.cell(
    "chain",
    label("FISCO BCOS 五节点", "四份业务合约", "身份 · 审核 · 签名发布"),
    840,
    690,
    320,
    130,
    style="fontSize=25;",
)
p.edge("browser", "api", "同源 HTTP", ports=(0.5, 1, 0.5, 0))
p.edge("api", "usecase", "角色、组织与所有权校验", ports=(0.5, 1, 0.5, 0))
p.edge("usecase", "tools", "后台任务", ports=(0.1, 1, 0.5, 0))
p.edge("usecase", "database", "数据库事务与文件摘要", ports=(0.5, 1, 0.5, 0))
p.edge("usecase", "chain", "命令、回执与逐块补扫", ports=(0.9, 1, 0.5, 0))
p.text(
    "boundary",
    "原文与报告放链下；摘要、授权和关键状态上链。五节点同机运行，用于课程实验。",
    40,
    865,
    1120,
    55,
    24,
)

out = OUT / "链证_详细系统架构与关键流程_V2.0_实际实现.drawio"
E.indent(mx, space="  ")
E.ElementTree(mx).write(out, encoding="utf-8", xml_declaration=True)
report = {
    "file": str(out),
    "pages": [p.diagram.attrib["name"] for p in PAGES],
    "scope": "Implemented V2.0 architecture verified against source and local integration evidence.",
    "reference_image": "User-provided shopping system diagram is the requested detail level, not a source of new implementation claims.",
}
(OUT / "图示说明.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
print(json.dumps(report, ensure_ascii=False))
