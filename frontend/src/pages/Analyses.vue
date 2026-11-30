<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, computed } from "vue";
import {
  RefreshCw,
  Download,
  ScanLine,
  CheckCircle2,
  Send,
  GitBranch,
  Search,
} from "lucide-vue-next";
import { api, type Row, label, num, date, short } from "../api";
import { useApp } from "../context";
import Heading from "../components/Heading.vue";
import Table from "../components/Table.vue";
import Modal from "../components/Modal.vue";
import Status from "../components/Status.vue";
import Chart from "../components/Chart.vue";
const { user, notify, refresh } = useApp();
const rows = ref<Row[]>([]),
  detail = ref<Row | null>(null),
  tab = ref("findings"),
  note = ref(""),
  busy = ref(false),
  query = ref(""),
  page = ref(1);
const listQuery = ref(""),
  stateFilter = ref("all");
const statusGroups = [
  { key: "all", name: "全部记录", states: [] },
  { key: "review", name: "待独立审核", states: ["RECORDED"] },
  {
    key: "running",
    name: "处理中",
    states: ["QUEUED", "RUNNING", "EVIDENCE_PENDING", "REVIEW_PENDING"],
  },
  { key: "approved", name: "已通过", states: ["APPROVED"] },
  { key: "failed", name: "未通过", states: ["FAILED", "REJECTED"] },
];
const filteredRows = computed(() =>
  rows.value.filter((r) => {
    const group = statusGroups.find((g) => g.key === stateFilter.value)!;
    return (
      (group.key === "all" || group.states.includes(r.state)) &&
      (r.software_name + " " + r.label)
        .toLowerCase()
        .includes(listQuery.value.toLowerCase())
    );
  }),
);
let timer: number | undefined;
async function load() {
  try {
    rows.value = await api("/analyses");
    if (detail.value) detail.value = await api("/analyses/" + detail.value.id);
  } catch (e) {
    notify((e as Error).message, true);
  }
}
async function open(row: Row) {
  try {
    detail.value = await api("/analyses/" + row.id);
    tab.value = "findings";
    note.value = "";
    query.value = "";
    page.value = 1;
  } catch (e) {
    notify((e as Error).message, true);
  }
}
async function review(approved: boolean) {
  if (!note.value.trim()) {
    notify("请填写审核意见", true);
    return;
  }
  busy.value = true;
  try {
    await api("/analyses/" + detail.value!.id + "/review", "POST", {
      approved,
      note: note.value,
    });
    notify("审核意见已提交链上确认");
    await load();
    refresh();
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
  }
}
async function publish() {
  busy.value = true;
  try {
    await api("/analyses/" + detail.value!.id + "/publish", "POST");
    notify("签名发布已提交，前往可信发布查看确认结果");
    await load();
    refresh();
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    busy.value = false;
  }
}
async function rescan() {
  try {
    await api("/versions/" + detail.value!.version_id + "/analyze", "POST");
    notify("已创建新的分析任务");
    detail.value = null;
    load();
  } catch (e) {
    notify((e as Error).message, true);
  }
}
const items = computed<Row[]>(() =>
  ((detail.value?.[tab.value] || []) as Row[]).filter((r) =>
    JSON.stringify(r).toLowerCase().includes(query.value.toLowerCase()),
  ),
);
const visible = computed(() =>
  items.value.slice((page.value - 1) * 30, page.value * 30),
);
const graph = computed(() => {
  const nodes = (detail.value?.components || []).slice(0, 65);
  const ids = new Set(nodes.map((r: Row) => r.ref_id));
  return {
    tooltip: {},
    series: [
      {
        type: "graph",
        layout: "force",
        roam: true,
        label: { show: true, fontSize: 11 },
        force: { repulsion: 180, edgeLength: 80 },
        data: nodes.map((r: Row) => ({
          id: r.ref_id,
          name: r.name,
          symbolSize: 22,
          itemStyle: { color: "#5268c4" },
        })),
        links: (detail.value?.dependencies || [])
          .filter((r: Row) => ids.has(r.from_ref) && ids.has(r.to_ref))
          .map((r: Row) => ({ source: r.from_ref, target: r.to_ref })),
        lineStyle: { color: "#9ba8c4", curveness: 0.1 },
        edgeSymbol: ["none", "arrow"],
      },
    ],
  };
});
onMounted(() => {
  load();
  timer = window.setInterval(load, 6000);
});
onBeforeUnmount(() => clearInterval(timer));
</script>
<template>
  <Heading
    eyebrow="ANALYSIS & REVIEW"
    title="分析与审核"
    description="每次分析固定漏洞库快照，保留组件、风险与独立审核证据。"
    ><button class="secondary" @click="load">
      <RefreshCw :size="17" />刷新任务
    </button></Heading
  >
  <section class="panel">
    <div class="toolbar">
      <div class="search">
        <Search :size="18" /><input
          v-model="listQuery"
          aria-label="搜索分析记录"
          placeholder="搜索软件名称或版本"
        />
      </div>
      <span class="muted">{{ filteredRows.length }} 条记录</span>
    </div>
    <div class="filter-tabs" aria-label="按分析状态筛选">
      <button
        v-for="group in statusGroups"
        :key="group.key"
        :class="{ selected: stateFilter === group.key }"
        :aria-pressed="stateFilter === group.key"
        @click="stateFilter = group.key"
      >
        {{ group.name
        }}<span>{{
          group.key === "all"
            ? rows.length
            : rows.filter((r) => group.states.includes(r.state)).length
        }}</span>
      </button>
    </div>
    <Table
      :rows="filteredRows"
      :columns="[
        { key: 'software_name', label: '软件 / 版本' },
        { key: 'state', label: '分析状态' },
        { key: 'component_count', label: '组件' },
        { key: 'vulnerability_count', label: '漏洞编号' },
        { key: 'created', label: '提交时间' },
      ]"
      empty="等待上传软件包"
      ><template #cell-software_name="{ row }"
        ><button class="name-link" @click="open(row)">
          <span class="software-icon"><ScanLine :size="20" /></span
          ><span
            ><strong>{{ row.software_name }}</strong
            ><small>{{ row.label }} · {{ short(row.id, 8) }}</small></span
          >
        </button></template
      ><template #cell-state="{ row }"
        ><Status
          :value="
            row.state === 'QUEUED' ? row.job_state : row.state
          " /></template
      ><template #cell-created="{ row }">{{ date(row.created) }}</template
      ><template #actions="{ row }"
        ><button class="text-button" @click="open(row)">
          {{
            row.state === "RECORDED" && row.owner !== user?.id
              ? "查看并审核"
              : "查看报告"
          }}
        </button></template
      ></Table
    >
  </section>
  <Modal
    v-if="detail"
    :title="detail.software_name + ' · ' + detail.label"
    wide
    @close="detail = null"
    ><div class="section-title">
      <div>
        <span class="eyebrow">ANALYSIS {{ short(detail.id, 8) }}</span>
        <p class="help">
          {{ date(detail.created) }} ·
          {{ detail.input_kind === "SBOM" ? "上传的 SBOM 文档" : "软件压缩包" }}
        </p>
      </div>
      <Status :value="detail.state" />
    </div>
    <p v-if="detail.error" class="error">{{ detail.error }}</p>
    <div class="mini-metrics">
      <div>
        <span>组件数量</span><strong>{{ num(detail.component_count) }}</strong>
      </div>
      <div>
        <span>不同漏洞编号</span
        ><strong>{{ detail.vulnerability_count ?? "—" }}</strong>
      </div>
      <div>
        <span>严重命中</span
        ><strong class="risk">{{ detail.critical_count ?? "—" }}</strong>
      </div>
      <div>
        <span>引擎耗时</span
        ><strong>{{
          detail.scan_millis != null
            ? ((detail.sbom_millis + detail.scan_millis) / 1000).toFixed(2) +
              "s"
            : "—"
        }}</strong>
      </div>
    </div>
    <div class="evidence-line">
      <span>漏洞快照</span><span>{{ date(detail.snapshot?.built) }}</span
      ><code :title="detail.snapshot?.digest">{{
        short(detail.snapshot?.digest, 30)
      }}</code>
    </div>
    <div v-if="detail.report_hash" class="button-row">
      <a
        v-for="[key, name] in [
          ['spdx', 'SPDX'],
          ['cyclonedx', 'CycloneDX'],
          ['report', '漏洞报告'],
          ['manifest', '证据清单'],
        ]"
        :key="key"
        class="secondary small"
        :href="'/api/analyses/' + detail.id + '/files/' + key"
        ><Download :size="15" />{{ name }}</a
      ><button
        v-if="detail.owner === user?.id"
        class="secondary small"
        @click="rescan"
      >
        <RefreshCw :size="15" />再次分析
      </button>
    </div>
    <div class="tabs">
      <button
        v-for="[key, name] in [
          ['findings', '漏洞发现'],
          ['components', '软件组件'],
          ['dependencies', '依赖关系'],
        ]"
        :key="key"
        :class="{ selected: tab === key }"
        @click="
          tab = key;
          page = 1;
          query = '';
        "
      >
        {{ name }}
      </button>
    </div>
    <template v-if="tab !== 'dependencies'"
      ><div class="toolbar compact">
        <input
          v-model="query"
          aria-label="筛选报告"
          placeholder="筛选名称、版本或漏洞编号"
          @input="page = 1"
        /><span class="muted">{{ items.length }} 条</span>
      </div>
      <Table
        v-if="tab === 'findings'"
        :rows="visible"
        :columns="[
          { key: 'vulnerability_id', label: '漏洞编号' },
          { key: 'severity', label: '严重程度' },
          { key: 'component_name', label: '受影响组件' },
          { key: 'component_version', label: '版本' },
          { key: 'fix_versions', label: '修复版本' },
        ]"
        empty="本次扫描未发现匹配的漏洞"
        ><template #cell-severity="{ row }"
          ><span class="severity" :class="String(row.severity).toLowerCase()">{{
            label(row.severity)
          }}</span></template
        ></Table
      ><Table
        v-else
        :rows="visible"
        :columns="[
          { key: 'name', label: '组件名称' },
          { key: 'version', label: '版本' },
          { key: 'ecosystem', label: '生态' },
          { key: 'purl', label: 'PURL' },
        ]"
        ><template #cell-purl="{ row }"
          ><span class="mono" :title="row.purl">{{
            short(row.purl, 35)
          }}</span></template
        ></Table
      >
      <div class="pagination">
        <button class="secondary small" :disabled="page === 1" @click="page--">
          上一页</button
        ><span
          >{{ page }} / {{ Math.max(1, Math.ceil(items.length / 30)) }}</span
        ><button
          class="secondary small"
          :disabled="page * 30 >= items.length"
          @click="page++"
        >
          下一页
        </button>
      </div></template
    ><template v-else
      ><Chart
        v-if="detail.dependencies?.length"
        :option="graph"
        description="SBOM中声明的组件依赖关系图"
      />
      <div v-else class="empty">
        <GitBranch :size="28" /><strong>SBOM 未声明依赖关系</strong>
        <p>系统保留组件清单，不补造依赖边。</p>
      </div>
      <p class="help">
        图中展示前65个组件之间的文档声明关系。完整关系保留在下载的 SBOM 中。
      </p>
      <Table
        :rows="detail.dependencies?.slice(0, 20) || []"
        :columns="[
          { key: 'from_ref', label: '来源引用' },
          { key: 'to_ref', label: '目标引用' },
          { key: 'relation', label: '关系' },
        ]"
        ><template #cell-from_ref="{ row }"
          ><code :title="row.from_ref">{{
            short(row.from_ref, 30)
          }}</code></template
        ><template #cell-to_ref="{ row }"
          ><code :title="row.to_ref">{{
            short(row.to_ref, 30)
          }}</code></template
        ></Table
      ></template
    >
    <section v-if="detail.state === 'RECORDED'" class="review-box">
      <h3><CheckCircle2 :size="19" />独立审核</h3>
      <template
        v-if="
          detail.owner !== user?.id &&
          ['ADMIN', 'REVIEWER'].includes(user?.role)
        "
        ><label
          >审核意见<textarea
            v-model="note"
            maxlength="500"
            rows="3"
            placeholder="说明核对的文件、风险与发布建议"
          ></textarea>
        </label>
        <div class="form-actions">
          <button class="danger-ghost" :disabled="busy" @click="review(false)">
            驳回</button
          ><button class="primary" :disabled="busy" @click="review(true)">
            审核通过
          </button>
        </div></template
      >
      <p v-else>
        需要同一组织的另一名审核者核对报告并提交意见，发布者不能审核自己的记录。
      </p>
    </section>
    <section v-if="detail.review_note" class="review-box">
      <h3>审核意见</h3>
      <p>{{ detail.review_note }}</p>
    </section>
    <div
      v-if="
        detail.state === 'APPROVED' &&
        detail.owner === user?.id &&
        (!detail.publication_state ||
          (detail.publication_state === 'FAILED' && detail.publication_run_id === detail.id))
      "
      class="form-actions"
    >
      <button class="primary" :disabled="busy" @click="publish">
        <Send :size="17" />{{
          detail.publication_state === "FAILED" ? "重新签名发布" : "签名并发布此分析"
        }}
      </button>
    </div></Modal
  >
</template>
