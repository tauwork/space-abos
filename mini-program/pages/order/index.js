const { request, login } = require('../../utils/api')
Page({
  data: { order: null },
  async onLoad(query) {
    await login()
    const order = await request(`/api/mp/v1/booking/orders/${query.id}`)
    this.setData({ order })
  },
})
