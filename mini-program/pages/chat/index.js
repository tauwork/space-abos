const { request, login } = require('../../utils/api')
Page({
  data: { sessionId: 0, messages: [], text: '' },
  async onLoad(query) {
    await login()
    const session = await request('/api/mp/v1/ai/sessions', { method: 'POST' })
    this.setData({ sessionId: session.id })
    if (query.q) this.send(decodeURIComponent(query.q))
  },
  onInput(e) { this.setData({ text: e.detail.value }) },
  sendTap() { this.send(this.data.text) },
  async send(text) {
    if (!text) return
    const result = await request(`/api/mp/v1/ai/sessions/${this.data.sessionId}/messages`, { method: 'POST', data: { content: text } })
    const messages = this.data.messages.concat([{ role: 'user', content: text }, { role: 'assistant', content: result.reply, cards: result.cards, draft_id: result.draft_id }])
    this.setData({ messages, text: '' })
  },
  async confirm(e) {
    await request(`/api/mp/v1/ai/drafts/${e.currentTarget.dataset.id}/confirm`, { method: 'POST', data: {} })
    wx.showToast({ title: '已提交' })
  },
  async handoff() {
    await request(`/api/mp/v1/ai/sessions/${this.data.sessionId}/handoff`, { method: 'POST' })
    wx.showToast({ title: '已转管家' })
  },
})
