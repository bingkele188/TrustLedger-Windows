<script setup lang="ts">
import { computed } from "vue";
import {
  Plus,
  Package,
  Fingerprint,
  ScanLine,
  Send,
  ShieldCheck,
  FileCheck2,
  Layers3,
  Activity,
  Clock3,
  Database,
  ClipboardCheck,
} from "lucide-vue-next";
import { useApp } from "../context";
import { num, date, label, short } from "../api";
import Heading from "../components/Heading.vue";
import Status from "../components/Status.vue";
const { summary, navigate, user } = useApp();
const canPublish = computed(() =>
  ["ADMIN", "PUBLISHER"].includes(user.value?.role),
);
const cards = [
  {
    key: "software",
    name: "软件资产",
    hint: "已登记的软件项目",
    icon: Package,
    route: "software",
    tone: "blue",
  },
  {
    key: "identities",
    name: "有效数字身份",
    hint: "组织及软件的有效身份",
    icon: Fingerprint,
    route: "identity",
    tone: "violet",
  },
  {
    key: "analyses",
    name: "分析记录",
    hint: "保留每次扫描的证据",
    icon: ScanLine,
    route: "analyses",
    tone: "teal",
  },
  {
    key: "publications",
    name: "可信发布",
    hint: "已生效且未撤销的发布",
    icon: Send,
    route: "publications",
    tone: "amber",
  },
];
const severityColors: Record<string, string> = {
  Critical: "#c33e55",
  High: "#e2784c",
  Medium: "#dba94b",
  Low: "#3d9c99",
  Negligible: "#7c8ba4",
  Unknown: "#b0b8c8",
};
const risks = computed(() =>
  ["Critical", "High", "Medium", "Low", "Negligible", "Unknown"].map(
    (name) => ({
      name,
      color: severityColors[name],
      count: Number(
        (summary.value.severity || []).find((r: any) => r.severity === name)
          ?.count || 0,
      ),
    }),
  ),
);
const totalRisks = computed(() =>
  risks.value.reduce((sum, r) => sum + r.count, 0),
);
const riskMaximum = computed(() =>
  Math.max(1, ...risks.value.map((r) => r.count)),
);
const ring = computed(() => {
  let position = 0;
  return totalRisks.value
    ? "conic-gradient(" +
        risks.value
          .filter((r) => r.count)
          .map((r) => {
            const start = position;
            position += (r.count / totalRisks.value) * 100;
            return r.color + " " + start + "% " + position + "%";
          })
          .join(",") +
        ")"
    : "#e9edf4";
});
const chainRows = computed(() => [
  {
    name: "Hyperledger Fabric",
    purpose: "身份登记与生命周期",
    icon: Fingerprint,
    connected: summary.value.chain?.fabric?.connected,
    height: summary.value.chain?.fabric?.height,
    nodes: summary.value.chain?.fabric?.orderers || [],
    tone: "blue",
    nodeLabel: "排序节点",
  },
  {
    name: "FISCO BCOS",
    purpose: "扫描存证与可信发布",
    icon: Layers3,
    connected: summary.value.chain?.fiscoConnected,
    height: summary.value.chain?.height,
    nodes: summary.value.chain?.nodes || [],
    tone: "teal",
    nodeLabel: "共识节点",
  },
]);
const flow = [
  {
    title: "登记身份",
    detail: "建立软件档案",
    icon: Fingerprint,
    route: "software",
  },
  {
    title: "组件分析",
    detail: "识别依赖与风险",
    icon: ScanLine,
    route: "analyses",
  },
  {
    title: "独立审核",
    detail: "另一成员核对证据",
    icon: ClipboardCheck,
    route: "analyses",
  },
  {
    title: "签名发布",
    detail: "将发布证据上链",
    icon: Send,
    route: "publications",
  },
  {
    title: "文件核验",
    detail: "比对来源与完整性",
    icon: FileCheck2,
    route: "verification",
  },
];
const actions: Record<string, string> = {
  CREATE_USER: "创建组织成员",
  ANALYSIS_COMPLETE: "软件分析完成",
  UPLOAD_VERSION: "上传软件版本",
  PUBLISH: "提交可信发布",
  IDENTITY_CREATE: "登记数字身份",
  IDENTITY_ROTATE: "轮换身份密钥",
  IDENTITY_UPDATE: "更新身份文档",
  IDENTITY_DEACTIVATE: "停用数字身份",
};
</script>
<template>
  <Heading
    eyebrow="WORKSPACE OVERVIEW"
    title="工作台"
    description="从数字身份到可信发布，掌握每一份软件的进展。"
  >
    <button class="secondary" @click="navigate('verification')">
      <FileCheck2 :size="17" />核验文件
    </button>
    <button v-if="canPublish" class="primary" @click="navigate('software')">
      <Plus :size="18" />登记软件
    </button>
  </Heading>

  <section class="overview-intro">
    <div class="trust-hero">
      <div class="hero-copy">
        <span class="hero-eyebrow">SOFTWARE SUPPLY CHAIN</span>
        <h2>每一次软件发布，<br />都有据可循。</h2>
        <p>
          把身份、组件与发布证据，<br
            class="hero-break"
          />连接成一条可追溯的信任路径。
        </p>
        <div class="hero-tags">
          <span>分布式数字身份</span><span>双链证据</span><span>独立审核</span>
        </div>
      </div>
      <div class="trust-emblem" aria-hidden="true">
        <div class="emblem-orbit orbit-one"></div>
        <div class="emblem-orbit orbit-two"></div>
        <div class="emblem-core">
          <ShieldCheck :size="54" :stroke-width="1.2" />
        </div>
        <span class="emblem-chip chip-identity"
          ><Fingerprint :size="19" />身份</span
        >
        <span class="emblem-chip chip-proof"
          ><FileCheck2 :size="19" />证据</span
        >
        <span class="orbit-point point-one"></span
        ><span class="orbit-point point-two"></span>
      </div>
    </div>
    <div class="review-spotlight">
      <div class="spotlight-label">
        <span class="tone-icon amber"><ClipboardCheck :size="20" /></span
        ><span>需要关注</span><span class="soft-tag">本组织</span>
      </div>
      <div class="review-number">
        <strong>{{ num(summary.counts?.reviews) }}</strong
        ><span>份分析待独立审核</span>
      </div>
      <p>
        {{
          summary.counts?.reviews
            ? "证据已存档，等待同组织的另一位成员核对。"
            : "暂无待审核分析，可以登记软件或核验已发布文件。"
        }}
      </p>
      <button class="secondary full" @click="navigate('analyses')">
        <ClipboardCheck :size="17" />查看分析与审核
      </button>
    </div>
  </section>

  <section class="overview-metrics" aria-label="工作区汇总">
    <button
      v-for="c in cards"
      :key="c.key"
      class="overview-metric"
      @click="navigate(c.route)"
    >
      <div class="metric-topline">
        <span>{{ c.name }}</span
        ><span class="tone-icon" :class="c.tone"
          ><component :is="c.icon" :size="19"
        /></span>
      </div>
      <strong>{{ num(summary.counts?.[c.key]) }}</strong
      ><small>{{ c.hint }}</small>
    </button>
  </section>

  <div class="overview-grid">
    <section class="panel risk-panel">
      <header class="panel-head">
        <div>
          <h2>风险概览</h2>
          <p>本组织全部分析中的漏洞命中次数</p>
        </div>
        <button class="text-button" @click="navigate('analyses')">
          查看报告
        </button>
      </header>
      <div v-if="totalRisks" class="risk-body">
        <div
          class="risk-ring"
          :style="{ background: ring }"
          role="img"
          :aria-label="'累计漏洞命中 ' + totalRisks + ' 次，分级数量见右侧列表'"
        >
          <div>
            <span>累计命中</span><strong>{{ num(totalRisks) }}</strong
            ><small>跨分析记录汇总</small>
          </div>
        </div>
        <div class="risk-bars">
          <div v-for="r in risks" :key="r.name" class="risk-row">
            <div>
              <span
                ><i :style="{ background: r.color }"></i
                >{{ label(r.name) }}</span
              ><strong>{{ num(r.count) }}</strong>
            </div>
            <div class="risk-track">
              <span
                :style="{
                  width: (r.count / riskMaximum) * 100 + '%',
                  background: r.color,
                }"
              ></span>
            </div>
          </div>
        </div>
      </div>
      <div v-else class="empty">
        <ScanLine :size="32" /><strong>等待第一份风险报告</strong>
        <p>上传软件包并完成分析后，真实结果将显示在这里。</p>
      </div>
      <div class="panel-note">
        <ShieldCheck :size="15" />风险数据来自固定漏洞库快照，可追溯至原始报告。
      </div>
    </section>

    <section class="panel dual-chain-panel">
      <header class="panel-head">
        <div>
          <h2>双链运行状态</h2>
          <p>身份与证据，各有归属</p>
        </div>
        <span class="soft-tag">本机网络</span>
      </header>
      <div
        v-for="chain in chainRows"
        :key="chain.name"
        class="chain-summary-row"
      >
        <div class="chain-summary-title">
          <span class="tone-icon" :class="chain.tone"
            ><component :is="chain.icon" :size="21"
          /></span>
          <div>
            <h3>{{ chain.name }}</h3>
            <p>{{ chain.purpose }}</p>
          </div>
          <span class="network-state" :class="{ connected: chain.connected }">{{
            chain.connected ? "已连接" : "待核查"
          }}</span>
        </div>
        <div class="chain-summary-stats">
          <span
            >区块高度
            <strong>{{
              chain.height == null ? "—" : "# " + num(chain.height)
            }}</strong></span
          ><span
            >{{ chain.nodeLabel }}
            <strong
              >{{ chain.nodes.filter((n: any) => n.reachable).length }} /
              {{ chain.nodes.length }}</strong
            ><small>端口可达</small></span
          >
        </div>
      </div>
      <div class="chain-panel-footer">
        <span>两链确认后，身份才正式生效。</span
        ><button
          v-if="user?.role === 'ADMIN'"
          class="text-button"
          @click="navigate('platform')"
        >
          网络详情
        </button>
      </div>
    </section>

    <section class="panel recent-panel">
      <header class="panel-head">
        <div>
          <h2>最近活动</h2>
          <p>操作发生时的状态记录</p>
        </div>
        <Activity :size="20" />
      </header>
      <div v-if="!summary.activity?.length" class="empty">
        <Clock3 :size="28" /><strong>还没有操作记录</strong>
      </div>
      <div
        v-for="item in (summary.activity || []).slice(0, 6)"
        :key="item.id"
        class="recent-row"
      >
        <span class="recent-icon"
          ><component
            :is="
              item.action.includes('IDENTITY')
                ? Fingerprint
                : item.action.includes('ANALYSIS')
                  ? ScanLine
                  : Package
            "
            :size="17"
        /></span>
        <div>
          <strong>{{ actions[item.action] || item.action }}</strong
          ><small
            >{{ item.username || "系统" }}<span>·</span
            >{{ date(item.created) }}</small
          >
        </div>
        <Status :value="item.result === 'SAVED' ? '已保存' : item.result" />
      </div>
    </section>

    <section class="panel intelligence-panel">
      <header class="panel-head">
        <div>
          <h2>漏洞情报库</h2>
          <p>每份分析绑定一个确定的快照</p>
        </div>
        <span class="tone-icon violet"><Database :size="20" /></span>
      </header>
      <div class="intelligence-value">
        <span>已收录不同 CVE 编号</span
        ><strong>{{ num(summary.vulnerability?.active?.cve_count) }}</strong>
      </div>
      <dl class="compact-dl">
        <dt>来源与编号条目</dt>
        <dd>{{ num(summary.vulnerability?.active?.record_count) }}</dd>
        <dt>快照构建时间</dt>
        <dd>{{ date(summary.vulnerability?.active?.built) }}</dd>
        <dt>快照摘要</dt>
        <dd class="mono" :title="summary.vulnerability?.active?.digest">
          {{ short(summary.vulnerability?.active?.digest, 24) }}
        </dd>
      </dl>
      <div class="intelligence-footer">
        <Status
          :value="summary.vulnerability?.active ? 'READY' : 'RUNNING'"
        /><button class="text-button" @click="navigate('vulnerabilities')">
          浏览漏洞情报
        </button>
      </div>
    </section>
  </div>

  <section class="workflow-panel" aria-label="可信发布流程">
    <div class="workflow-title">
      <ShieldCheck :size="19" /><strong>一份软件的可信旅程</strong
      ><span>从登记到核验，证据始终相连。</span>
    </div>
    <div class="workflow-steps">
      <button
        v-for="step in flow"
        :key="step.title"
        @click="navigate(step.route)"
      >
        <component :is="step.icon" :size="21" /><span
          ><strong>{{ step.title }}</strong
          ><small>{{ step.detail }}</small></span
        >
      </button>
    </div>
  </section>
</template>
