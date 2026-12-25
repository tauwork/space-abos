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

function exchange(code, nickname) {
  const app = getApp()
  return request('/api/mp/v1/auth/wechat-login', {
    method: 'POST',
    data: { code, nickname },
  }).then((data) => {
    app.globalData.token = data.access_token
    return data
  })
}

function login() {
  const app = getApp()
  if (app.globalData.token) return Promise.resolve()
  return new Promise((resolve, reject) => {
    wx.login({
      success(loginRes) {
        const code = loginRes.code
        if (!code) {
          exchange('dev:local-user', '前海演示客户').then(resolve).catch(reject)
          return
        }
        exchange(code, '前海客户').catch((err) => {
          // App Secret 未配置时，开发环境回退到开发登录，保证模拟器可继续操作。
          if (String(err.message || '').indexOf('App Secret') >= 0) {
            return exchange(`dev:${code}`, '前海演示客户')
          }
          throw err
        }).then(resolve).catch(reject)
      },
      fail() {
        exchange('dev:local-user', '前海演示客户').then(resolve).catch(reject)
      },
    })
  })
}

module.exports = { request, login }
