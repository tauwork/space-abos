const { request, login } = require('../../utils/api')
Page({
  data: { orders: [], works: [], bills: [] },
  async onShow() {
    await login()
    const [orders, works, bills] = await Promise.all([
      request('/api/mp/v1/booking/orders'),
      request('/api/mp/v1/work-orders'),
      request('/api/mp/v1/bills'),
    ])
    this.setData({ orders, works, bills })
  },
  open(e) { wx.navigateTo({ url: `/pages/order/index?id=${e.currentTarget.dataset.id}` }) },
  async repair() {
    await request('/api/mp/v1/work-orders', { method: 'POST', data: { title: '报修', content: '客户从我的页面提交' } })
    this.onShow()
  },
})
