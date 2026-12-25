const { request } = require('../../utils/api')
Page({
  data: { home: null, error: '' },
  onShow() {
    request('/api/mp/v1/home').then((home) => this.setData({ home })).catch((err) => this.setData({ error: err.message }))
  },
  ask(e) {
    wx.navigateTo({ url: `/pages/chat/index?q=${encodeURIComponent(e.currentTarget.dataset.q)}` })
  },
  go(e) {
    wx.switchTab({ url: e.currentTarget.dataset.url })
  },
})
