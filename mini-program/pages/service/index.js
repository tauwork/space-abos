const { request, login } = require('../../utils/api')
Page({
  data: { services: [], policies: [], listings: [] },
  onShow() {
    Promise.all([
      request('/api/mp/v1/services'),
      request('/api/mp/v1/policies'),
      request('/api/mp/v1/listings'),
    ]).then(([services, policies, listings]) => this.setData({ services, policies, listings }))
  },
  async apply(e) {
    await login()
    const item = this.data.services[e.currentTarget.dataset.index]
    const result = await request('/api/mp/v1/service-requests', { method: 'POST', data: { service_item_id: item.id, title: item.name } })
    wx.showToast({ title: result.request_no })
  },
  async viewing() {
    await login()
    const result = await request('/api/mp/v1/service-requests', { method: 'POST', data: { category: 'viewing', title: '预约看房', remark: '来自园区介绍' } })
    wx.showToast({ title: result.request_no })
  },
})
