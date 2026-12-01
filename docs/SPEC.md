# 剧场装台时段对话检索 · 业务规格

只继承允许的对话槽位，先过滤剧场条文权限和版本，再逐项核验装台要求。

演出制作统筹使用 `result.decision` 处理针对进场时段和卸货通道的追问。最终交付为带有效条文出处的装台窗口答复或转人工筹备单。

有效请求的业务拒绝在结果体保留原因与交接动作。格式错误返回 422。输入时间使用样例所列业务日序或相对分钟，窗口结束点采用各阶段声明的比较方式。运行凭证按规范化 UTF-8 JSON 计算摘要，可用 `verify` 核对。

## 决策阶段

### turn_bindings

只继承同场地的剧组和业务日；切换场地时必须重新给出这两个字段。

输入字段 `turns`。
  
对账字段 `booking.venue`、`booking.question`、`inherited`。

### clause_access

先根据场馆、适用日和角色限定可搜索条款，留存每类截断数量。

输入字段 `booking`、`clause_book`、`role`。
  
对账字段 `visible_rules.0.id`、`filter_stats.permission`、`filter_stats.date`。

### loading_retrieval

按主题召回可见条文，优先当前有效的最高版次，同版冲突进入多条证据。

输入字段 `visible_rules`、`booking`、`required_topics`。
  
对账字段 `retrieved_topics`、`rule_hits.0.sources.0.id`、`asked`。

### slot_evidence

把时点需求与每个主题的高版规则逐项对照，条款冲突和没证据分别记录。允许、过早等可定位到门位的证据同时给出该门位的条文开放分钟。

输入字段 `rule_hits`、`required_topics`、`requested_minute`。
  
对账字段 `evidence.0.state`、`evidence.0.gate`、`evidence.0.citations.0.id`。

### production_reply

只有完整上下文和逐项证据均许可时发出装台答复，否则出筹备交接单。追问里的同一叫法（如灯光架和音响架都叫“架子”）由 `required_topics` 展开成逐项主题，证据带条文门位与开放分钟。原定时间没有共用窗口时，先看车队最晚进场时间再改约，赶不上就转筹备：各项门位一致且共用开放时刻不晚于 `fleet_deadline_minute` 时发 `reschedule-loadin` 改约单（派 stage-door、不带追问、时刻取各解释开放分钟的最大值，对每种解释都有效）；门位不一致、证据缺失或冲突、没有最晚进场时间或赶不上时维持 `manual-coordination` 筹备交接单，追问照旧。

输入字段 `booking`、`evidence`、`requested_minute`、`fleet_deadline_minute`。
  
对账字段 `decision`、`handoff.desk`、`handoff.evidence.0.citations.0.id`。
