const { request, login } = require('../../utils/api')
Page({
  data: { type: 'meeting', rows: [] },
  onShow() { this.load('meeting') },
  load(type) {
    const units = { hour: '小时', day: '天', month: '月', session: '场' }
    request(`/api/mp/v1/booking/resources?resource_type=${type}`).then((rows) => {
      rows.forEach((row) => { row.price_unit = units[row.price_unit] || row.price_unit })
      this.setData({ type, rows })
    })
  },
  pick(e) { this.load(e.currentTarget.dataset.type) },
  async book(e) {
    await login()
    const row = this.data.rows[e.currentTarget.dataset.index]
    const slot = (row.slots || []).find((item) => item.status === 'free')
    const start = slot ? slot.start_at : '2026-12-26 10:00:00'
    const end = slot ? slot.end_at : '2026-12-26 11:00:00'
    const order = await request('/api/mp/v1/booking/orders', { method: 'POST', data: { resource_id: row.id, start_at: start, end_at: end, contact_name: '示例客户' } })
    wx.navigateTo({ url: `/pages/order/index?id=${order.id}` })
  },
})
