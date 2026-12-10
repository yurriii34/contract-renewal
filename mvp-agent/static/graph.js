// 轻量 SVG 知识图谱：无第三方依赖，按分组环形布局，点击节点看详情
(function () {
  const COLORS = {
    center: '#3370ff', contract: '#3370ff', link: '#7b61ff', doc: '#00a8a8',
    evidence: '#ff7d00', role: '#f53f3f', rule: '#f53f3f',
    audit: '#00b42a', account: '#86909c'
  };
  const RADIUS = {center: 0, contract: 150, evidence: 205, link: 255, doc: 315,
                  role: 225, rule: 275, audit: 330, account: 300};
  // 每组起始角度不同，避免多组节点挤在同一扇区
  const GROUP_OFFSET = {contract: -Math.PI/2, evidence: -Math.PI/2 + 0.35,
    link: 0.18, doc: 0.55, role: -Math.PI/2 + 0.1, rule: -Math.PI/2 + 0.6,
    audit: 0.9, account: -0.6};
  const GROUP_ORDER = ['contract', 'evidence', 'link', 'doc', 'role', 'rule', 'audit', 'account'];

  function el(tag, attrs, text) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    Object.keys(attrs || {}).forEach(k => node.setAttribute(k, attrs[k]));
    if (text != null) node.textContent = text;
    return node;
  }

  function positions(nodes) {
    const groups = {};
    nodes.forEach(n => { (groups[n.group] = groups[n.group] || []).push(n); });
    const result = {};
    GROUP_ORDER.forEach(g => {
      const arr = groups[g] || [];
      const r = RADIUS[g] || 200;
      arr.forEach((n, i) => {
        const offset = GROUP_OFFSET[g] != null ? GROUP_OFFSET[g] : 0;
        const angle = offset + (2 * Math.PI * i) / Math.max(arr.length, 1);
        result[n.id] = {
          x: 400 + r * Math.cos(angle),
          y: 300 + r * Math.sin(angle)
        };
      });
    });
    result['center'] = {x: 400, y: 300};
    return result;
  }

  window.renderGraph = function (svg, data, onPick) {
    svg.innerHTML = '';
    svg.setAttribute('viewBox', '0 0 800 660');
    const pos = positions(data.nodes || []);
    const edgeLayer = el('g', {opacity: '.55'});
    const nodeLayer = el('g', {});
    (data.edges || []).forEach(e => {
      const a = pos[e.source], b = pos[e.target];
      if (!a || !b) return;
      const line = el('line', {x1: a.x, y1: a.y, x2: b.x, y2: b.y,
        stroke: '#c9cdd4', 'stroke-width': '1.2'});
      edgeLayer.appendChild(line);
    });
    (data.nodes || []).forEach(n => {
      const p = pos[n.id];
      if (!p) return;
      const g = el('g', {style: 'cursor:pointer'});
      const isCenter = n.group === 'center';
      const r = isCenter ? 34 : (n.group === 'contract' ? 17 : 12);
      const color = COLORS[n.group] || '#86909c';
      g.appendChild(el('circle', {cx: p.x, cy: p.y, r: r + 5, fill: color, opacity: '.12'}));
      g.appendChild(el('circle', {cx: p.x, cy: p.y, r: r, fill: color, stroke: '#fff', 'stroke-width': '2'}));
      const label = String(n.label || n.id).length > 12 ? String(n.label).slice(0, 11) + '…' : n.label;
      g.appendChild(el('text', {x: p.x, y: p.y + r + 15, 'text-anchor': 'middle',
        'font-size': isCenter ? '14' : '11', fill: '#1f2329', 'font-weight': isCenter ? '700' : '500'}, label));
      g.addEventListener('click', () => onPick && onPick(n));
      g.appendChild(el('title', {}, n.label));
      nodeLayer.appendChild(g);
    });
    svg.appendChild(edgeLayer);
    svg.appendChild(nodeLayer);
  };

  window.graphLegend = function () {
    return [
      ['contract', '合同事实'], ['evidence', '证据'], ['link', '关联编号'],
      ['doc', '单据'], ['role', '角色'], ['rule', '红线'],
      ['audit', '审计事件'], ['account', '账号']
    ];
  };
})();
