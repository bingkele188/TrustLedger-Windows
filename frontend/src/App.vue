<script setup lang="ts">
import {
  ref,
  computed,
  provide,
  onMounted,
  onBeforeUnmount,
  defineAsyncComponent,
} from "vue";
import {
  ShieldCheck,
  LayoutDashboard,
  Package,
  Fingerprint,
  ScanLine,
  Bug,
  Send,
  FileCheck2,
  Network,
  Users,
  LogOut,
  Menu,
  ChevronRight,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  X,
  Search,
  Command,
  FolderKanban,
  LockKeyhole,
} from "lucide-vue-next";
import { api, csrf, label, type Row } from "./api";
import Login from "./pages/Login.vue";
import Modal from "./components/Modal.vue";
import type { Context } from "./context";
const user = ref<Row | null>(null),
  setup = ref(false),
  ready = ref(false),
  summary = ref<Row>({}),
  page = ref(location.hash.slice(1) || "overview"),
  mobile = ref(false),
  toast = ref(""),
  toastError = ref(false),
  refreshing = ref(false);
const commandOpen = ref(false),
  commandQuery = ref("");
let timer: number | undefined, toastTimer: number | undefined;
const nav = [
  { id: "overview", name: "工作台", icon: LayoutDashboard, group: "工作空间" },
  { id: "software", name: "软件资产", icon: Package, group: "工作空间" },
  { id: "identity", name: "数字身份", icon: Fingerprint, group: "工作空间" },
  { id: "analyses", name: "分析与审核", icon: ScanLine, group: "可信供应链" },
  { id: "vulnerabilities", name: "漏洞情报", icon: Bug, group: "可信供应链" },
  { id: "publications", name: "可信发布", icon: Send, group: "可信供应链" },
  {
    id: "verification",
    name: "文件核验",
    icon: FileCheck2,
    group: "可信供应链",
  },
  {
    id: "platform",
    name: "联盟链与任务",
    icon: Network,
    admin: true,
    group: "组织管理",
  },
  {
    id: "members",
    name: "组织成员",
    icon: Users,
    admin: true,
    group: "组织管理",
  },
];
const allowedNav = computed(() =>
  nav.filter((n) => !n.admin || user.value?.role === "ADMIN"),
);
const navGroups = computed(() => [
  ...new Set(allowedNav.value.map((n) => n.group)),
]);
const commandResults = computed(() =>
  allowedNav.value.filter((n) =>
    (n.name + n.id + n.group)
      .toLowerCase()
      .includes(commandQuery.value.trim().toLowerCase()),
  ),
);
function openCommand() {
  commandQuery.value = "";
  commandOpen.value = true;
}
function focusMain() {
  document.getElementById("main-content")?.focus();
}
function keyboard(e: KeyboardEvent) {
  if (user.value && (e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    openCommand();
  }
  if (e.key === "Escape") mobile.value = false;
}
const pages: Record<string, any> = {
  overview: defineAsyncComponent(() => import("./pages/Overview.vue")),
  software: defineAsyncComponent(() => import("./pages/Software.vue")),
  identity: defineAsyncComponent(() => import("./pages/Identity.vue")),
  analyses: defineAsyncComponent(() => import("./pages/Analyses.vue")),
  vulnerabilities: defineAsyncComponent(
    () => import("./pages/Vulnerabilities.vue"),
  ),
  publications: defineAsyncComponent(() => import("./pages/Publications.vue")),
  verification: defineAsyncComponent(() => import("./pages/Verification.vue")),
  platform: defineAsyncComponent(() => import("./pages/Platform.vue")),
  members: defineAsyncComponent(() => import("./pages/Members.vue")),
};
const title = computed(
  () => nav.find((n) => n.id === page.value)?.name || "工作台",
);
function notify(text: string, error = false) {
  toast.value = text;
  toastError.value = error;
  clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => (toast.value = ""), 6500);
}
async function refresh() {
  if (!user.value) return;
  refreshing.value = true;
  try {
    summary.value = await api("/overview");
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    refreshing.value = false;
  }
}
function navigate(id: string) {
  location.hash = id;
  page.value = id;
  mobile.value = false;
  commandOpen.value = false;
  window.scrollTo(0, 0);
}
function route() {
  page.value = pages[location.hash.slice(1)]
    ? location.hash.slice(1)
    : "overview";
  mobile.value = false;
  window.scrollTo(0, 0);
}
async function session() {
  try {
    await csrf();
    const s = await api("/session");
    setup.value = s.setupRequired;
    user.value = s.user;
    if (user.value) await refresh();
  } catch (e) {
    notify((e as Error).message, true);
  }
  ready.value = true;
}
async function logout() {
  try {
    await api("/logout", "POST");
    user.value = null;
    commandOpen.value = false;
    await csrf();
  } catch (e) {
    notify((e as Error).message, true);
  }
}
function expired() {
  user.value = null;
  notify("登录已过期，请重新登录", true);
}
provide<Context>("trustledger", { user, summary, notify, refresh, navigate });
onMounted(() => {
  session();
  window.addEventListener("hashchange", route);
  window.addEventListener("session-expired", expired);
  window.addEventListener("keydown", keyboard);
  timer = window.setInterval(refresh, 20000);
});
onBeforeUnmount(() => {
  clearInterval(timer);
  window.removeEventListener("hashchange", route);
  window.removeEventListener("session-expired", expired);
  window.removeEventListener("keydown", keyboard);
});
</script>
<template>
  <div v-if="!ready" class="boot">
    <ShieldCheck :size="36" />
    <h2>正在连接链证工作区…</h2>
  </div>
  <Login v-else-if="!user" :setup="setup" @logged="session" />
  <div v-else class="workspace">
    <a class="skip-link" href="#main-content" @click.prevent="focusMain"
      >跳到主要内容</a
    >
    <div v-if="mobile" class="nav-shade" @click="mobile = false"></div>
    <aside class="sidebar" :class="{ open: mobile }">
      <a href="#overview" class="brand" @click="navigate('overview')">
        <span class="brand-mark"><ShieldCheck :size="25" /></span>
        <span class="brand-copy"
          ><strong>链证</strong><small>TrustLedger</small></span
        >
        <span class="edition-tag">CONSOLE</span>
      </a>
      <div class="workspace-switch">
        <span class="workspace-avatar"><FolderKanban :size="18" /></span>
        <div>
          <strong>软件可信工作区</strong
          ><small>组织 {{ user.org }} · 本机环境</small>
        </div>
      </div>
      <nav id="primary-nav" aria-label="主导航">
        <div v-for="group in navGroups" :key="group" class="nav-group">
          <span class="nav-label">{{ group }}</span>
          <a
            v-for="n in allowedNav.filter((n) => n.group === group)"
            :key="n.id"
            :href="'#' + n.id"
            :class="{ active: page === n.id }"
            :aria-current="page === n.id ? 'page' : undefined"
            @click="navigate(n.id)"
            ><component :is="n.icon" :size="19" /><span>{{ n.name }}</span
            ><span
              v-if="n.id === 'analyses' && summary.counts?.reviews"
              class="nav-count"
              >{{ summary.counts.reviews }}</span
            ></a
          >
        </div>
      </nav>
      <div class="sidebar-bottom">
        <div
          class="connection"
          :class="{ 'connection-warning': !summary.chain?.connected }"
        >
          <i :class="{ off: !summary.chain?.connected }"></i
          ><span>{{
            summary.chain?.connected ? "双链已连接" : "链上状态待核查"
          }}</span
          ><small>Fabric · FISCO</small>
        </div>
        <div class="user">
          <span class="avatar">{{
            user.username?.slice(0, 1).toUpperCase()
          }}</span>
          <div>
            <strong>{{ user.username }}</strong
            ><small>{{ label(user.role) }}</small>
          </div>
          <button class="icon-button" aria-label="退出登录" @click="logout">
            <LogOut :size="18" />
          </button>
        </div>
      </div>
    </aside>
    <div class="main">
      <header class="topbar">
        <div class="breadcrumb">
          <button
            class="icon-button menu"
            aria-label="展开导航"
            :aria-expanded="mobile"
            aria-controls="primary-nav"
            @click="mobile = !mobile"
          >
            <Menu /></button
          ><span>我的工作区</span><ChevronRight :size="14" /><strong>{{
            title
          }}</strong>
        </div>
        <div class="top-actions">
          <button
            class="command-trigger"
            @click="openCommand"
            aria-label="快捷导航"
          >
            <Search :size="17" /><span>快速前往…</span
            ><kbd><Command :size="12" /> K</kbd>
          </button>
          <span class="local-tag"><LockKeyhole :size="14" />本机环境</span>
          <button
            class="icon-button"
            aria-label="刷新工作区"
            :disabled="refreshing"
            @click="refresh"
          >
            <RefreshCw :size="18" :class="{ spin: refreshing }" />
          </button>
        </div>
      </header>
      <main id="main-content" tabindex="-1" class="content">
        <div v-if="user.chainStatus !== 'CONFIRMED'" class="notice">
          账户链上授权正在确认，完成后即可登记和发布软件。<button
            @click="session"
          >
            刷新账户状态
          </button>
        </div>
        <component :is="pages[page] || pages.overview" :key="page" />
      </main>
      <footer class="footer">
        <span>TrustLedger</span><span>软件身份 · 风险分析 · 可信发布</span
        ><span>本机课程项目 / V2</span>
      </footer>
    </div>
  </div>
  <Modal
    v-if="commandOpen && user"
    title="快捷导航"
    @close="commandOpen = false"
  >
    <div class="command-search">
      <Search :size="20" /><input
        v-model="commandQuery"
        autofocus
        placeholder="输入功能名称，例如：数字身份"
        aria-label="搜索功能"
        @keydown.enter.prevent="
          commandResults[0] && navigate(commandResults[0].id)
        "
      />
    </div>
    <div class="command-results">
      <button v-for="n in commandResults" :key="n.id" @click="navigate(n.id)">
        <component :is="n.icon" :size="21" /><span
          >{{ n.name }}<small>{{ n.group }}</small></span
        ><kbd>打开</kbd>
      </button>
      <p v-if="!commandResults.length" class="command-empty">
        没有找到相关功能，试试“软件”或“核验”。
      </p>
    </div>
    <p class="help">回车打开第一项，Esc 关闭。</p>
  </Modal>
  <div v-if="toast" class="toast" :class="{ error: toastError }" role="status">
    <AlertCircle v-if="toastError" :size="20" /><CheckCircle2
      v-else
      :size="20"
    /><span>{{ toast }}</span
    ><button class="icon-button" aria-label="关闭提示" @click="toast = ''">
      <X :size="17" />
    </button>
  </div>
</template>
