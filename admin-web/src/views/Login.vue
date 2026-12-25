<template>
  <div class="login">
    <el-card class="card">
      <h1>运营管理后台</h1>
      <p class="muted">示例环境。本地账号见项目说明，首次用于开发核对。</p>
      <el-form @submit.prevent="submit">
        <el-form-item label="账号"><el-input v-model="username" /></el-form-item>
        <el-form-item label="密码"><el-input v-model="password" type="password" show-password /></el-form-item>
        <el-button type="primary" native-type="submit" :loading="loading" style="width:100%">登录</el-button>
        <p v-if="error" class="error">{{ error }}</p>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, setToken } from '../api'

const router = useRouter()
const username = ref('admin')
const password = ref('')
const loading = ref(false)
const error = ref('')

async function submit() {
  loading.value = true
  error.value = ''
  try {
    const data = await api('/api/admin/v1/auth/login', { method: 'POST', body: JSON.stringify({ username: username.value, password: password.value }) })
    setToken(data.access_token)
    router.push('/')
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login { min-height: 100vh; display: grid; place-items: center; background: #0f3d4c; }
.card { width: 380px; }
h1 { margin: 0 0 8px; font-size: 22px; }
.error { color: #b42318; }
</style>
