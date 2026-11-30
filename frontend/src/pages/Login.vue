<script setup lang="ts">
import { ref } from "vue";
import {
  ShieldCheck,
  Fingerprint,
  ScanLine,
  FileCheck2,
  LockKeyhole,
  Eye,
  EyeOff,
  Layers3,
} from "lucide-vue-next";
import { api, csrf } from "../api";
const props = defineProps<{ setup: boolean }>();
const emit = defineEmits<{ logged: [] }>();
const username = ref(""),
  password = ref(""),
  organization = ref(""),
  busy = ref(false),
  error = ref(""),
  passwordVisible = ref(false);
async function submit() {
  busy.value = true;
  error.value = "";
  try {
    if (props.setup)
      await api("/setup", "POST", {
        username: username.value,
        password: password.value,
        organization: organization.value,
      });
    await api("/login", "POST", {
      username: username.value,
      password: password.value,
    });
    await csrf();
    emit("logged");
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <main class="login">
    <section class="login-story">
      <a class="brand" href="#overview"
        ><span class="brand-mark"><ShieldCheck :size="25" /></span
        ><span class="brand-copy"
          ><strong>链证</strong><small>TrustLedger</small></span
        ></a
      >
      <div class="login-narrative">
        <span class="hero-eyebrow">TRUST, WITH EVIDENCE.</span>
        <h1>值得信任的软件，<br />从可验证开始。</h1>
        <p>
          为软件建立身份，为每次变化留下证据。<br />一个工作区，连接可信发布的完整过程。
        </p>
        <div class="login-proof" aria-label="身份、组件与发布证据相连">
          <div class="proof-card">
            <span><Fingerprint :size="26" /></span><strong>数字身份</strong
            ><small>确认软件归属</small>
          </div>
          <div class="proof-link" aria-hidden="true">
            <span v-for="bead in 5" :key="bead" :style="{ '--bead': bead }"></span>
          </div>
          <div class="proof-card proof-card-raised">
            <span><ScanLine :size="26" /></span><strong>组件分析</strong
            ><small>看清依赖与风险</small>
          </div>
          <div class="proof-link proof-link-second" aria-hidden="true">
            <span v-for="bead in 5" :key="bead" :style="{ '--bead': bead }"></span>
          </div>
          <div class="proof-card">
            <span><FileCheck2 :size="26" /></span><strong>可信发布</strong
            ><small>留下可验证证据</small>
          </div>
        </div>
      </div>
      <div class="login-story-foot">
        <Layers3 :size="17" /><span>Hyperledger Fabric + FISCO BCOS</span
        ><small>本机课程项目</small>
      </div>
    </section>
    <section class="login-form">
      <span class="login-environment"
        ><LockKeyhole :size="15" />本机工作区</span
      >
      <div class="login-inner">
        <span class="login-form-symbol"><ShieldCheck :size="29" /></span>
        <span class="eyebrow">YOUR TRUST WORKSPACE</span>
        <h2>{{ setup ? "建立你的工作区" : "欢迎回到链证" }}</h2>
        <p>
          {{
            setup
              ? "创建组织与管理员账户，开始管理可信软件。"
              : "登录工作台，继续你的可信软件工作流。"
          }}
        </p>
        <form @submit.prevent="submit">
          <label v-if="setup"
            >组织名称<input
              v-model="organization"
              maxlength="100"
              required
              placeholder="例如：软件工程实验室"
              autocomplete="organization"
          /></label>
          <label
            >用户名<input
              v-model="username"
              required
              minlength="3"
              maxlength="48"
              autocomplete="username"
              placeholder="输入工作区用户名"
          /></label>
          <label
            >密码
            <span class="password-field"
              ><input
                v-model="password"
                aria-label="密码"
                required
                :minlength="setup ? 10 : 1"
                maxlength="128"
                :type="passwordVisible ? 'text' : 'password'"
                :autocomplete="setup ? 'new-password' : 'current-password'"
                placeholder="输入密码" /><button
                type="button"
                :aria-label="passwordVisible ? '隐藏密码' : '显示密码'"
                :aria-pressed="passwordVisible"
                @click="passwordVisible = !passwordVisible"
              >
                <EyeOff v-if="passwordVisible" :size="18" /><Eye
                  v-else
                  :size="18"
                /></button
            ></span>
          </label>
          <p v-if="setup" class="help">
            密码至少10位。账户的链上授权会在设置后自动完成。
          </p>
          <p v-if="error" class="error" role="alert">{{ error }}</p>
          <button class="primary full" :disabled="busy">
            {{ busy ? "正在处理…" : setup ? "创建工作区" : "登录工作台" }}
          </button>
        </form>
        <details v-if="!setup" class="login-help">
          <summary>第一次使用这个工作区？</summary>
          <p>
            请使用本机已有账号，或联系工作区管理员创建账号。全新安装会自动进入组织和管理员创建页面。
          </p>
        </details>
        <div class="login-note">
          <LockKeyhole :size="15" />本机运行 · 密钥加密保存
        </div>
      </div>
      <p class="login-copyright">链证 TrustLedger · 软件可信标识工作台</p>
    </section>
  </main>
</template>
