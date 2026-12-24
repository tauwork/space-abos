function request(path, options = {}) {
  const app = getApp()
  return new Promise((resolve, reject) => {
    wx.request({
      url: app.globalData.apiBase + path,
      method: options.method || 'GET',
      data: options.data || {},
      header: {
        'content-type': 'application/json',
        Authorization: app.globalData.token ? `Bearer ${app.globalData.token}` : '',
      },
      success(res) {
        if (res.statusCode >= 400) reject(new Error((res.data && res.data.detail) || '请求失败'))
        else resolve(res.data.data)
      },
      fail: reject,
    })
  })
}

function login() {
  const app = getApp()
  if (app.globalData.token) return Promise.resolve()
  return new Promise((resolve, reject) => {
    wx.login({
      success(loginRes) {
        const code = loginRes.code ? `dev:${loginRes.code}` : 'dev:local-user'
        request('/api/mp/v1/auth/wechat-login', { method: 'POST', data: { code, nickname: '示例客户' } })
          .then((data) => {
            app.globalData.token = data.access_token
            resolve(data)
          })
          .catch(reject)
      },
      fail() {
        request('/api/mp/v1/auth/wechat-login', { method: 'POST', data: { code: 'dev:local-user', nickname: '示例客户' } })
          .then((data) => {
            app.globalData.token = data.access_token
            resolve(data)
          })
          .catch(reject)
      },
    })
  })
}

module.exports = { request, login }
