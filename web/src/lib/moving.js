export const moveStatus = { open: '待核验', in_progress: '核验中', completed: '已完成', cancelled: '已取消' }
export const verificationStatus = { unverified: '待核验', suggested: '待确认匹配', confirmed: '已找到并更新', not_moved: '未搬走', lost: '已确认遗失' }
export const confidenceLabels = { high: '较高', medium: '中等', low: '较低' }
export function confirmation(entry, result, targetId, match) {
  if (result === 'found' && !targetId) throw new Error('请先选择物品的新位置')
  return { move_item_id: entry.move_item_id, item_id: entry.item_id, result,
    new_space_id: result === 'found' ? targetId : null, expected_version: entry.item_version, quantity_checked: result === 'found',
    evidence: result === 'found' && match?.evidence ? match.evidence : { source: 'moving_manual' } }
}
