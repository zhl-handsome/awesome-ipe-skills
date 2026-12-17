# ECharts 配置模板参考

## 折线图模板（时间序列）

```json
{
  "title": {
    "text": "标题",
    "left": "center"
  },
  "tooltip": {
    "trigger": "axis",
    "axisPointer": {
      "type": "cross"
    }
  },
  "legend": {
    "data": ["系列名称"],
    "bottom": "5%"
  },
  "grid": {
    "left": "10%",
    "right": "10%",
    "bottom": "20%",
    "top": "15%",
    "containLabel": true
  },
  "xAxis": {
    "type": "category",
    "data": ["2023-01", "2023-02", "2023-03"],
    "boundaryGap": false
  },
  "yAxis": {
    "type": "value",
    "axisLabel": {
      "formatter": "{value}"
    }
  },
  "series": [
    {
      "name": "系列名称",
      "type": "line",
      "smooth": true,
      "data": [10, 20, 15],
      "itemStyle": {
        "color": "#2E5BFF"
      },
      "areaStyle": {
        "opacity": 0.1
      }
    }
  ]
}
```

## 柱状图模板（对比数据）

```json
{
  "title": {
    "text": "标题",
    "left": "center"
  },
  "tooltip": {
    "trigger": "axis",
    "axisPointer": {
      "type": "shadow"
    }
  },
  "legend": {
    "data": ["系列A", "系列B"],
    "bottom": "5%"
  },
  "grid": {
    "left": "10%",
    "right": "10%",
    "bottom": "20%",
    "top": "15%",
    "containLabel": true
  },
  "xAxis": {
    "type": "category",
    "data": ["类别A", "类别B", "类别C"]
  },
  "yAxis": {
    "type": "value"
  },
  "series": [
    {
      "name": "系列A",
      "type": "bar",
      "data": [120, 200, 150],
      "itemStyle": {
        "color": "#2E5BFF"
      }
    },
    {
      "name": "系列B",
      "type": "bar",
      "data": [100, 180, 140],
      "itemStyle": {
        "color": "#00A870"
      }
    }
  ]
}
```

## 饼图模板（比例数据）

```json
{
  "title": {
    "text": "标题",
    "left": "center"
  },
  "tooltip": {
    "trigger": "item",
    "formatter": "{a} <br/>{b}: {c} ({d}%)"
  },
  "legend": {
    "orient": "vertical",
    "left": "left",
    "data": ["类别A", "类别B", "类别C"]
  },
  "series": [
    {
      "name": "系列名称",
      "type": "pie",
      "radius": ["40%", "70%"],
      "center": ["60%", "50%"],
      "data": [
        {"value": 335, "name": "类别A"},
        {"value": 310, "name": "类别B"},
        {"value": 234, "name": "类别C"}
      ],
      "itemStyle": {
        "borderRadius": 8,
        "borderColor": "#fff",
        "borderWidth": 2
      },
      "label": {
        "formatter": "{b}: {d}%"
      }
    }
  ]
}
```

## 科研配色方案

```javascript
const researchColors = [
  '#2E5BFF',  // 深蓝
  '#00A870',  // 青绿
  '#6C757D',  // 中灰
  '#E6A23C',  // 橙黄
  '#F56C6C',  // 柔红
  '#909399',  // 浅灰
  '#67C23A',  // 绿色
  '#409EFF',  // 亮蓝
  '#FBC423'   // 金黄
];
```

## 数值格式化示例

```javascript
// y轴标签格式化
"axisLabel": {
  "formatter": function(value) {
    if (value < 1) return value.toFixed(3);
    if (value < 100) return value.toFixed(2);
    return value.toFixed(1);
  }
}
```
