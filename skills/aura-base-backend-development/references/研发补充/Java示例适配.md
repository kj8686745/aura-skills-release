# Java 代码示例的类型适配

> 后端技能研发补充。沿用原工作稿中的规则编号以便检索。规范仓已提交的依据见[来源划分](来源与选择.md)。

本页保留原技能中已经改成显式类型和普通类的示例片段。先按原章节核对正反例、依赖与权限边界，再定位相应示例。业务 DTO、快照、导入失败明细和适配器名称只说明职责，不代表框架一定有这些类型。新代码按[类型和公共处理](复用与类型.md)执行，不能直接复制旧版示例中的局部类型推断、record 或锁定读。

## [能力详细说明](../standards/05-能力包/01-通用工具类/01-基础业务开发能力包/能力详细说明.md)

### 正确结构

```java
@Service
@RequiredArgsConstructor
public class DeviceConfigService {

    private final DeviceConfigMapper mapper;

    @Transactional
    public void update(Long id, DeviceUpdateCommand command) {
        Long tenantId = TenantContextHolder.getTenantId();
        AuraUser user = SecurityUtils.getUser();
        if (tenantId == null || user == null || user.getTenantId() == null
                || !tenantId.equals(user.getTenantId())) {
            throw new CustomException("身份与租户上下文不匹配");
        }
        int updated = mapper.updateOwned(id, tenantId, command.getValue(), user.getUsername());
        if (updated == 0) {
            throw new CustomException("配置不存在或无权访问");
        }
    }
}
```

### 19. Service 中如何使用数据库

Service 负责业务规则和事务，数据库读写通过 Mapper/Repository 完成：

```java
@Service
@RequiredArgsConstructor
public class DeviceConfigServiceImpl implements DeviceConfigService {

    private final DeviceConfigMapper mapper;
    private final DeviceConfigConvert convert;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public Long create(DeviceCreateCommand command) {
        validateBusinessRule(command);
        Long tenantId = TenantContextHolder.getTenantId();
        AuraUser user = SecurityUtils.getUser();
        if (tenantId == null || user == null || user.getTenantId() == null
                || !tenantId.equals(user.getTenantId())) {
            throw new CustomException("身份与租户上下文不匹配");
        }
        DeviceConfig entity = convert.toEntity(command);
        entity.setTenantId(tenantId);
        mapper.insert(entity);
        return entity.getId();
    }

    @Override
    @Transactional(readOnly = true)
    public DeviceView detail(Long id) {
        Long tenantId = TenantContextHolder.getTenantId();
        AuraUser user = SecurityUtils.getUser();
        if (tenantId == null || user == null || user.getTenantId() == null
                || !tenantId.equals(user.getTenantId())) {
            throw new CustomException("身份与租户上下文不匹配");
        }
        DeviceConfig entity = mapper.selectOne(
            Wrappers.<DeviceConfig>lambdaQuery()
                .eq(DeviceConfig::getId, id)
                .eq(DeviceConfig::getTenantId, tenantId));
        if (entity == null) {
            throw new CustomException("设备配置不存在");
        }
        return convert.toView(entity);
    }
}
```

### 23.5 代码组合

```java
@Getter
@Setter
public class DeviceUpdateCommand {
    /** 待更新配置值；按输入约定禁止空白。 */
    @NotBlank
    private String value;
}

@Getter
@AllArgsConstructor
public class DeviceConfigView {
    /** 配置记录标识。 */
    private final Long id;
    /** 允许公开的配置值。 */
    private final String value;
    /** 最近更新时间。 */
    private final LocalDateTime updateTime;
}

@Data
@TableName("device_config")
public class DeviceConfig extends BaseEntity {
    private Long tenantId;
    private String configValue;
}

@Mapper
public interface DeviceConfigMapper extends BaseMapper<DeviceConfig> {
    DeviceConfig selectOwned(@Param("id") Long id,
                             @Param("tenantId") Long tenantId);

    int updateOwned(@Param("id") Long id,
                    @Param("tenantId") Long tenantId,
                    @Param("value") String value,
                    @Param("operator") String operator);
}
```

### 23.5 代码组合

XML 的 `com.example.device.mapper` 和 `com.example.device.entity` 必须替换为实际包名；数据库时间函数应按项目数据库方言确认。接口、Service 和 SQL 的方法名与参数名应保持一致：

```java
@RestController
@RequestMapping("/device/config")
@RequiredArgsConstructor
public class DeviceConfigController {
    private final DeviceConfigService service;

    @GetMapping("/{id}")
    @HasPermission("device:config:view")
    public R<DeviceConfigView> detail(@PathVariable Long id) {
        return R.ok(service.detail(id));
    }

    @PutMapping("/{id}")
    @HasPermission("device:config:update")
    @SysLog("修改设备配置")
    public R<Void> update(@PathVariable Long id,
                          @Valid @RequestBody DeviceUpdateCommand command) {
        service.update(id, command);
        return R.ok();
    }
}

@Service
@RequiredArgsConstructor
public class DeviceConfigService {
    private final DeviceConfigMapper mapper;

    @Transactional(readOnly = true)
    public DeviceConfigView detail(Long id) {
        Long tenantId = TenantContextHolder.getTenantId();
        AuraUser user = SecurityUtils.getUser();
        if (tenantId == null || user == null || user.getTenantId() == null
                || !tenantId.equals(user.getTenantId())) {
            throw new CustomException("身份与租户上下文不匹配");
        }
        DeviceConfig entity = mapper.selectOwned(id, tenantId);
        if (entity == null) {
            throw new CustomException("配置不存在或无权访问");
        }
        return new DeviceConfigView(entity.getId(), entity.getConfigValue(), entity.getUpdateTime());
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(Long id, DeviceUpdateCommand command) {
        Long tenantId = TenantContextHolder.getTenantId();
        AuraUser user = SecurityUtils.getUser();
        if (tenantId == null || user == null || user.getTenantId() == null
                || !tenantId.equals(user.getTenantId())) {
            throw new CustomException("身份与租户上下文不匹配");
        }
        int updated = mapper.updateOwned(id, tenantId, command.getValue(), user.getUsername());
        if (updated == 0) {
            throw new CustomException("配置不存在或无权访问");
        }
    }
}
```

## [03-基础能力详细说明](../standards/05-能力包/01-通用工具类/03-基础通用支撑能力包/03-基础能力详细说明.md)

### 4.4 正确用法

```java
@PutMapping("/{id}")
@HasPermission("device:config:update")
public R<Void> update(@PathVariable Long id, @Valid @RequestBody DeviceUpdateCommand command) {
    deviceService.update(id, command);
    return R.ok();
}

AuraUser currentUser = SecurityUtils.getUser();
if (currentUser == null) {
    throw new UnauthenticatedException();
}
String operator = currentUser.getUsername();
```

### 5.4 正确用法

```java
public class DeviceConfig extends BaseEntity {
    private String deviceCode;
    private String configValue;
}

AuraUser user = SecurityUtils.getUser();
Long tenantId = TenantContextHolder.getTenantId();
if (user == null || tenantId == null || !tenantId.equals(user.getTenantId())) {
    throw new CustomException("身份与租户上下文不匹配");
}
String key = "aura:device:tenant:" + tenantId + ":detail:" + deviceId;
```

## [05-基础能力使用示例](../standards/05-能力包/01-通用工具类/03-基础通用支撑能力包/05-基础能力使用示例.md)

### 3. Service

```java
@Service
@RequiredArgsConstructor
public class DeviceConfigService {

    private final DeviceConfigMapper mapper;

    @Transactional(readOnly = true)
    public DeviceView detail(Long id) {
        Long tenantId = requireTenantId();
        String key = "aura:device:tenant:" + tenantId + ":detail:" + id;
        DeviceView cached = RedisUtils.get(key);
        if (cached != null) {
            return cached;
        }
        DeviceView value = mapper.selectView(id, tenantId);
        if (value != null) {
            RedisUtils.set(key, value, 300);
        }
        return value;
    }

    @Transactional
    public void update(Long id, DeviceUpdateCommand command) {
        Long tenantId = requireTenantId();
        AuraUser currentUser = SecurityUtils.getUser();
        String operator = currentUser.getUsername();
        int affected = mapper.updateConfig(id, tenantId, command, operator);
        if (affected != 1) {
            throw new CustomException("设备配置不存在或无权修改");
        }
        String key = "aura:device:tenant:" + tenantId + ":detail:" + id;
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                RedisUtils.delete(key);
            }
        });
    }

    public DeviceView auditSnapshot(Long id) {
        return mapper.selectView(id, requireTenantId());
    }

    private Long requireTenantId() {
        AuraUser currentUser = SecurityUtils.getUser();
        Long tenantId = TenantContextHolder.getTenantId();
        if (currentUser == null || tenantId == null || !tenantId.equals(currentUser.getTenantId())) {
            throw new CustomException("身份与租户上下文不匹配");
        }
        return tenantId;
    }
}
```

## [能力详细说明](../standards/05-能力包/01-通用工具类/04-文件任务与实时交互能力包/能力详细说明.md)

### 容量目标与当前候选实现的差距

```java
// TaskExportRow、已冻结的snapshot与taskQueries属于业务类型。
@ExportMonitor("任务清单")
public ExportJob exportTasks(TaskQuery query) {
    AuthorizedQuerySnapshot snapshot = taskQueries.freezeAuthorizedQuery(query);
    return PartitionedStreamingExcelExport.job("任务清单.zip", TaskExportRow.class,
            (offset, limit) -> taskQueries.readPage(snapshot, offset, limit),
            new PartitionedStreamingExcelExport.Config(1000, 2_000_000L, 100_000L, 20, "任务", "任务清单"));
}
```

### 正确方向

```java
@PostMapping("/import")
public R<ImportResult> importDevices(
        @RequestExcel List<DeviceImportRow> rows, BindingResult bindingResult) {
    // 默认监听器将有效行和错误分别保存；返回的rows不代表原文件全部行。
    // 下列适配器是业务类型，按本版BindingResult target/ErrorMessage契约实现。
    List<ImportFailure> failures = importErrorAdapter.from(bindingResult);
    if (!failures.isEmpty()) {
        // 本例采用整单拒绝：任何写入前通过项目统一错误契约反馈失败行。
        throw importErrorAdapter.toBusinessException(failures);
    }
    return R.ok(deviceImportService.importRows(rows));
}
```

## [01-代码组织与接口入口](../standards/01-基础编码规范/03-后端基础编码规范/01-代码组织与接口入口.md)

### 完整正确示例

```java
public AlertRuleResponse enable(EnableAlertRuleCommand command, UserContext context) {
    AlertRule rule = repository.findVisible(command.ruleId(), context.scope())
        .orElseThrow(() -> new AlertRuleNotFoundException(command.ruleId()));
    rule.enable(context.userId());
    repository.save(rule);
    return AlertRuleResponse.from(rule);
}
```

### 错误示例

```java
@PostMapping("/alert-rule/{id}/enable")
public AlertRuleEntity enable(@PathVariable Long id) {
    AlertRuleEntity entity = mapper.selectById(id);
    entity.setStatus("ENABLED");
    mapper.updateById(entity);
    messageClient.send("alert-rule-enabled", entity);
    return entity;
}
```

### 完整正确示例

```java
@PostMapping("/device-groups")
R<DeviceGroupResponse> create(@Valid @RequestBody CreateDeviceGroupRequest request) {
    return R.ok(DeviceGroupResponse.from(service.create(request.toCommand())));
}

@GetMapping("/device-groups/{id}")
R<DeviceGroupResponse> get(@PathVariable long id) {
    return R.ok(DeviceGroupResponse.from(service.get(id)));
}

@PutMapping("/device-groups/{id}")
R<DeviceGroupResponse> update(@PathVariable long id,
                              @Valid @RequestBody UpdateDeviceGroupRequest request) {
    return R.ok(DeviceGroupResponse.from(service.update(id, request.toCommand())));
}

@GetMapping("/device-groups")
R<PageResult<DeviceGroupResponse>> list(@Valid DeviceGroupQuery query) {
    IPage<DeviceGroupResponse> page = service.list(query).convert(DeviceGroupResponse::from);
    return R.ok(toPageResult(page));
}

public DeviceGroup create(CreateDeviceGroupCommand command) {
    DeviceGroupRule.validate(command);
    return repository.save(DeviceGroup.create(command));
}

public DeviceGroup get(long id) {
    return repository.findById(id)
        .orElseThrow(() -> new DeviceGroupNotFoundException(id));
}

@Transactional
public DeviceGroup update(long id, UpdateDeviceGroupCommand command) {
    DeviceGroupRule.validate(command);
    DeviceGroup group = get(id);
    group.requireVersion(command.version());
    int changed = repository.updateIfVersion(id, command.version(), command);
    if (changed != 1) {
        throw new ConcurrentDeviceGroupModificationException(id);
    }
    return get(id); // 读取已提交到当前事务的最新字段和版本
}

public Page<DeviceGroup> list(DeviceGroupQuery query) {
    if (query.page() < 1 || query.size() < 1 || query.size() > 100) {
        throw new InvalidPageRequestException();
    }
    SortSpec sort = SortWhitelist.resolve(query.sort());
    return repository.findPage(query.page(), query.size(), sort);
}
```

### 错误示例

```java
public Object create(Map<String, Object> body) {
    int changed = mapper.insert(body);
    return changed;
}

public List<?> list(String sort, String where) {
    return mapper.select("select * from device_group where " + where + " order by " + sort);
}
```

## [02-应用用例与业务模型](../standards/01-基础编码规范/03-后端基础编码规范/02-应用用例与业务模型.md)

### 完整正确示例

```java
public ReviewResult submit(SubmitReviewCommand command) {
    Review review = repository.findById(command.reviewId())
        .orElseThrow(() -> new ReviewNotFoundException(command.reviewId()));

    review.ensureOwner(command.operatorId());
    review.requireTransition(command.version());
    ReviewStatus target = switch (command.action()) {
        case APPROVE -> ReviewStatus.APPROVED;
        case REJECT -> ReviewStatus.REJECTED;
    };
    int changed = repository.updateStatusIfVersionAndState(
        review.id(), command.operatorId(), command.version(),
        ReviewStatus.PENDING_REVIEW, target);
    if (changed != 1) {
        throw new ConcurrentReviewModificationException();
    }
    return ReviewResult.changed(review.id(), target);
}

public void requireTransition(long expectedVersion) {
    if (status != ReviewStatus.PENDING_REVIEW) {
        throw new InvalidReviewStateException(status);
    }
    if (version != expectedVersion) {
        throw new ConcurrentReviewModificationException();
    }
}
```

### 完整正确示例

```java
@Transactional
public WorkOrderResult update(UpdateWorkOrderCommand command, UserContext context) {
    WorkOrder order = workOrderRepository.findVisibleById(command.id(), context.scope())
        .orElseThrow(() -> new WorkOrderNotFoundException(command.id()));
    order.requireEditable(command.version());

    List<WorkOrderItemCommand> requestedItems = command.items().stream()
        .map(itemMapper::toCommandItem)
        .toList();
    itemValidator.requireUniqueMaterialCode(requestedItems);
    itemValidator.requireAllowedItems(requestedItems, context.scope());

    WorkOrderItemChanges changes = itemDiffCalculator.compare(order.items(), requestedItems);
    int changed = workOrderRepository.updateHeaderIfVersionAndStatus(
        order.id(), context.scope(), command.version(), WorkOrderStatus.EDITABLE,
        command.title(), command.remark());
    if (changed != 1) {
        throw new ConcurrentWorkOrderModificationException(order.id());
    }
    workOrderItemRepository.applyChanges(order.id(), changes);
    return WorkOrderResult.from(
        workOrderRepository.findVisibleWithItems(order.id(), context.scope()));
}
```

### 错误示例

```java
public void update(UpdateWorkOrderCommand command) {
    workOrderMapper.updateHeader(command);
    for (UpdateWorkOrderItemCommand item : command.items()) {
        workOrderItemMapper.insert(item);
    }
}
```

### 完整正确示例

```java
public BillingRuleResponse create(CreateBillingRuleCommand command, UserContext context) {
    BillingPeriod range = billingPeriod.of(command.startsAt(), command.endsAt(), businessClock.zone());
    billingRuleRepository.requireNoOverlap(command.serviceId(), range, context.scope());
    serviceCatalog.requireBillable(command.serviceId(), context.scope());

    BillingRule rule = BillingRule.create(
        command.serviceId(), range,
        Money.of(command.unitPrice(), command.currency()),
        Quantity.of(command.quantity(), command.unit()),
        businessClock.now());
    billingRuleRepository.save(rule);
    return BillingRuleResponse.from(rule);
}
```

### 完整正确示例

```java
@Getter
@EqualsAndHashCode
@ToString
public final class Money {
    /** 已按币种精度规范化的金额。 */
    private final BigDecimal amount;
    /** 金额所属币种；Currency为本示例业务类型。 */
    private final Currency currency;

    private Money(BigDecimal amount, Currency currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public static Money of(BigDecimal amount, Currency currency) {
        if (amount == null || currency == null || amount.signum() < 0) {
            throw new BusinessValidationException("INVALID_AMOUNT");
        }
        return new Money(amount.setScale(currency.defaultFractionDigits(), RoundingMode.HALF_UP), currency);
    }
}
```

### 错误示例

```java
public Map<String, Object> create(CreateRuleRequest request) {
    BillingRuleEntity entity = new BillingRuleEntity();
    entity.setPrice(Double.parseDouble(request.price()));
    entity.setStartsAt(LocalDateTime.now().toString());
    mapper.insert(entity);
    return Map.of("data", entity);
}
```

## [03-数据访问与缓存](../standards/01-基础编码规范/03-后端基础编码规范/03-数据访问与缓存.md)

### 完整正确示例

```java
public IPage<DeviceResponse> list(DeviceQueryRequest request, UserContext context) {
    DeviceQuery query = request.toQuery();
    DataAccessScope scope = scopeProvider.resolve(context);
    SortSpec sort = SortWhitelist.resolve(request.sort()).withIdTieBreaker();
    PageRequest page = PageRequest.requireRange(request.page(), request.pageSize(), 200);

    return repository.findPage(query, scope, sort, page)
        .convert(DeviceResponse::from);
}

public ExportFileRef writeExport(ExportTask task) {
    DataAccessScope scope = scopeProvider.resolveFor(task.operatorId());
    SortSpec sort = DeviceSort.byId(); // 游标顺序必须稳定且唯一
    ExportCursor cursor = ExportCursor.start();
    long total = 0;
    ExportTempRef temporary;
    try (ExportFileWriter writer = exportFiles.createTemporary(task.id())) {
        while (true) {
            scopeProvider.requireStillValid(task.operatorId(), scope);
            DeviceScanBatch batch = repository.readNext(task.query(), scope, sort, cursor, 500);
            if (batch.isEmpty()) break;
            if (total + batch.size() > 50_000) throw new ExportLimitExceededException();
            writer.write(batch.items().stream().map(DeviceExportRow::from).toList());
            total += batch.size();
            cursor = batch.nextCursor();
            exportTasks.recordProgress(task.id(), total);
        }
        temporary = writer.finish();
    }
    return exportFiles.publish(temporary); // 文件关闭成功后才发布
}
```

### 完整正确示例

```java
public DeviceGroupTreeResponse queryTree(DeviceGroupTreeQuery query, UserContext context) {
    int depth = Math.min(query.maxDepthOrDefault(), 5);
    DataAccessScope scope = groupScopeProvider.resolve(context);

    if (query.rootId() != null && !repository.isVisible(query.rootId(), scope)) {
        throw new AccessDeniedException("ROOT_NOT_VISIBLE");
    }

    List<DeviceGroupNodeRecord> nodes = repository.findVisibleTreeNodes(query.rootId(), scope, depth);
    DeviceGroupTree tree = treeAssembler.build(nodes, depth);
    return DeviceGroupTreeResponse.from(tree);
}
```

### 完整正确示例

```java
public DeviceGroupTree build(List<DeviceGroupNodeRecord> records, int maxDepth) {
    Map<Long, DeviceGroupNodeRecord> byId = records.stream().collect(toMap(DeviceGroupNodeRecord::id, identity()));
    List<DeviceGroupNode> roots = new ArrayList<DeviceGroupNode>();
    for (DeviceGroupNodeRecord record : records) {
        if (record.parentId() == null || !byId.containsKey(record.parentId())) {
            roots.add(toTreeNode(record, byId, maxDepth, new HashSet<>()));
        }
    }
    return new DeviceGroupTree(roots);
}
```

### 完整正确示例

```java
public DeviceCapabilityConfig get(DeviceId deviceId) {
    Optional<DeviceCapabilityConfig> cached = cachePort.readIfAvailable(deviceId);
    if (cached.isPresent() && cached.get().isUsable(clock.instant())) {
        return cached.get();
    }
    DeviceCapabilityConfig value = boundedLoader.load(deviceId, Duration.ofSeconds(2), () -> {
        DeviceCapabilityEntity source = repository.findRequired(deviceId);
        return DeviceCapabilityConfig.from(source, clock.instant());
    });
    cachePort.putIfNewer(deviceId, value, Duration.ofSeconds(30));
    return value;
}

// 控制命令或其他要求最新配置的路径不使用上面的缓存读取方法。
public DeviceCapabilityConfig getCurrent(DeviceId deviceId) {
    return DeviceCapabilityConfig.from(repository.findRequired(deviceId), clock.instant());
}

@Transactional
public void update(UpdateCapabilityCommand command) {
    int changed = repository.updateIfVersion(command.deviceId(), command.expectedVersion(), command);
    if (changed != 1) {
        throw new ConcurrentCapabilityModificationException(command.deviceId());
    }
    invalidationOutbox.record(command.deviceId(), command.expectedVersion() + 1);
}

public void invalidateAfterCommit(CacheInvalidation event) {
    cachePort.evict(event.deviceId());
    invalidationOutbox.markDelivered(event.id());
}
```

## [04-外部调用与能力接入](../standards/01-基础编码规范/03-后端基础编码规范/04-外部调用与能力接入.md)

### 正确示例

```java
@Getter
@AllArgsConstructor
final class DeviceStatus {
    /** 已确认的设备标识。 */
    private final String deviceId;
    /** 适配后的在线状态。 */
    private final boolean online;
}

@Getter
@NoArgsConstructor
@AllArgsConstructor
final class RemoteStatusReply {
    /** 下游在线状态，null表示契约字段缺失。 */
    private Boolean online;
    public void setOnline(Boolean online) { this.online = online; }
}

interface DeviceStatusPort {
    DeviceStatus query(String deviceId);
}

final class QueryDeviceStatusService {
    private final DeviceStatusPort deviceStatusPort;

    QueryDeviceStatusService(DeviceStatusPort deviceStatusPort) {
        this.deviceStatusPort = deviceStatusPort;
    }

    DeviceStatus queryStatus(String deviceId) {
        return deviceStatusPort.query(deviceId);
    }
}

final class DeviceStatusAdapter implements DeviceStatusPort {
    private final RemoteStatusTransport remoteStatusTransport;
    private final ReadOnlyRetryPolicy retryPolicy;

    DeviceStatusAdapter(RemoteStatusTransport transport, ReadOnlyRetryPolicy retryPolicy) {
        this.remoteStatusTransport = transport;
        this.retryPolicy = retryPolicy;
    }

    public DeviceStatus query(String deviceId) {
        // 两次是总尝试次数，包含首次调用；整个过程不得超过三秒。
        RemoteStatusReply reply = retryPolicy.executeReadOnly(
            () -> remoteStatusTransport.query(deviceId, Duration.ofSeconds(1)),
            2, Duration.ofSeconds(3),
            error -> error instanceof RemoteTimeoutException
                || error instanceof RemoteBusyException);

        if (reply == null || reply.getOnline() == null) {
            throw new DependencyContractException("设备状态响应不完整");
        }
        return new DeviceStatus(deviceId, reply.getOnline());
    }
}
```

### 错误示例

```java
public Object queryStatus(String deviceId) {
    InternalStatusClient client = new InternalStatusClient("http://status-internal:8080");
    try {
        return client.rawQuery(deviceId);
    } catch (Exception ignored) {
        return Map.of("success", true);
    }
}
```

### 完整正确示例

```java
public DeviceOverviewResponse query(DeviceOverviewQuery query, RequestContext context) {
    DeviceSnapshot device = deviceClient.getRequired(query.deviceId(), context)
        .orElseThrow(() -> new DeviceNotFoundException(query.deviceId()));

    Future<LocationSnapshot> locationFuture = asyncExecutor.submit(() -> locationClient.getLatest(device.id(), context));
    Future<VideoAvailability> videoFuture = asyncExecutor.submit(() -> videoClient.getAvailability(device.id(), context));

    Optional<LocationSnapshot> location = dependencyResultResolver.optional(
        "location", locationFuture, Duration.ofSeconds(1), context);
    Optional<VideoAvailability> video = dependencyResultResolver.optional(
        "video", videoFuture, Duration.ofSeconds(1), context);

    return DeviceOverviewResponse.of(
        deviceMapper.toSummary(device),
        locationMapper.toSection(location),
        videoMapper.toSection(video));
}
```

## [05-异步批处理与并发](../standards/01-基础编码规范/03-后端基础编码规范/05-异步批处理与并发.md)

### 完整正确示例

```java
public ImportAccepted submit(ImportDeviceRequest request) {
    importLimits.requireFileSize(request.fileSize());
    fileStore.requireDurable(request.fileRef());
    IdempotencyKey key = IdempotencyKey.from(request.fileHash(), request.operatorId());
    ImportTask task = taskRepository.createPendingIfAbsent(
        key, request.fileRef(), request.operatorId(), clock.instant().plus(importLimits.maxDuration()));
    return ImportAccepted.of(task.id(), task.status());
}

public void runDueTasks() {
    // 由受控工作者领取 PENDING 或租约已过期的 RUNNING 任务；领取与状态变更必须是原子操作。
    for (TaskClaim claim : taskRepository.claimDueTasks(20, Duration.ofMinutes(2))) {
        process(claim);
    }
}

public void process(TaskClaim claim) {
    ImportTask task = taskRepository.requireClaimed(claim);
    long rowCount = 0;
    try (ImportRowReader<DeviceImportRow> rows = fileStore.open(task.fileRef())) {
        for (ImportRowBatch<DeviceImportRow> batch : rows.batchesOf(500)) {
            if (taskRepository.markCancelledIfRequested(claim)) {
                return;
            }
            taskRepository.requireBeforeDeadline(claim, clock.instant());
            rowCount += batch.size();
            importLimits.requireRowCount(rowCount);
            batchService.importAndRecordOnce(claim, batch.number(), batch.rows());
            taskRepository.renewClaim(claim);
        }
        taskRepository.finishFromRecordedProgress(claim);
    } catch (TaskDeadlineExceededException e) {
        taskRepository.markTimeoutIfClaimed(claim);
    } catch (Exception e) {
        taskRepository.markFailedIfClaimed(claim, FailureCode.classify(e));
    }
}
```

### 错误示例

```java
public String importFile(MultipartFile file) {
    byte[] rows = file.getInputStream().readAllBytes();
    for (byte row : rows) {
        mapper.insert(row);
    }
    return "导入成功";
}
```

### 完整正确示例

```java
public ExportTaskResult create(ExportDeviceCommand command, UserContext context) {
    DataAccessScope scope = scopeProvider.resolve(context);
    ValidatedExportQuery query = exportQueryValidator.validate(command.query(), scope);
    exportPolicy.requireAllowedColumns(command.columns(), context);

    ExportTask task = exportTaskRepository.create(new ExportTaskDraft(
        context.userId(), context.tenantId(), query.snapshot(), command.columns()));
    exportDispatcher.submit(task.id());
    return ExportTaskResult.accepted(task.id(), task.status());
}
```

### 完整正确示例

```java
public void execute(ExportTaskId taskId) {
    ExportTask task = exportTaskRepository.start(taskId);
    try (ExportFileWriter writer = temporaryFileStore.open(task.outputName())) {
        ExportCursor cursor = ExportCursor.start(task.querySnapshot());
        while (cursor.hasNext()) {
            DeviceScanPage page = deviceRepository.scan(task.querySnapshot(), cursor, 500);
            writer.write(page.records().stream()
                .map(record -> exportRowMapper.toRow(record, task.allowedColumns()))
                .toList());
            cursor = page.nextCursor();
            exportTaskRepository.updateProgress(task.id(), cursor.processedCount());
        }
        ExportFileRef fileRef = fileStore.publishRestricted(task.outputName(), task.owner());
        exportTaskRepository.complete(task.id(), fileRef);
    } catch (Exception exception) {
        temporaryFileStore.deleteQuietly(task.outputName());
        exportTaskRepository.fail(task.id(), exportErrorClassifier.classify(exception));
        throw exception;
    }
}
```

## [06-异常上下文与实现质量](../standards/01-基础编码规范/03-后端基础编码规范/06-异常上下文与实现质量.md)

### 完整正确示例

```java
public SyncResult sync(SyncDeviceCommand command, RequestContext context) {
    context.requireTenant();
    Device device = repository.findVisible(command.deviceId(), context.scope())
        .orElseThrow(() -> new DeviceNotFoundException(command.deviceId()));

    try {
        RemoteSyncReply remote = deviceClient.sync(device.externalId(), context.traceId());
        return SyncResult.success(resultMapper.from(remote));
    } catch (RemoteTimeoutException e) {
        log.warn("device sync timeout", context.traceId(), device.id());
        return SyncResult.pending("REMOTE_TIMEOUT");
    }
}

```

### 完整正确示例

```java
@Getter
@Setter
@ConfigurationProperties("device.client")
public class DeviceClientProperties {
    /** 外部设备服务地址，来自受控配置。 */
    private URI baseUrl;
    /** 建立连接的超时。 */
    private Duration connectTimeout;
    /** 等待响应的超时。 */
    private Duration readTimeout;
}

public final class BusinessClock {
    public static Instant now(Clock clock) {
        return Instant.now(clock);
    }
}
```

### 错误示例

```java
DeviceClient client = new DeviceClient("http://10.0.0.12:8080", "prod-secret");
public final class CommonUtil {
    public static Object doAnything(Object value, String mode) { ... }
}
```

### 完整正确示例

```java
@Test
void submit_should_transition_state_and_publish_event() {
    ReviewOrder order = fixture.reviewableOrder();
    orderRepository.save(order);

    ReviewResult result = service.submit(new SubmitReviewCommand(order.id()), userWithPermission());

    assertThat(result.status()).isEqualTo(ReviewStatus.SUBMITTED);
    assertThat(orderRepository.get(order.id()).status()).isEqualTo(ReviewStatus.SUBMITTED);
    verify(eventPublisher).publish(argThat(event ->
        event.type().equals("REVIEW_SUBMITTED") && event.aggregateId().equals(order.id())));
}
```

### 完整正确示例

```java
@Test
void submit_should_reject_when_state_is_not_reviewable() {
    ReviewOrder order = fixture.alreadySubmittedOrder();
    orderRepository.save(order);

    assertThatThrownBy(() -> service.submit(
        new SubmitReviewCommand(order.id()), userWithPermission()))
        .isInstanceOf(BusinessValidationException.class)
        .hasMessage("ORDER_STATE_NOT_REVIEWABLE");
    verifyNoInteractions(eventPublisher);
}
```

### 完整正确示例

```java
@Test
void message_failure_should_be_distinguishable_from_business_failure() {
    ReviewOrder order = fixture.reviewableOrder();
    orderRepository.save(order);
    doThrow(new MessageTransportUnavailable()).when(eventPublisher).publish(any());

    ReviewResult result = service.submit(new SubmitReviewCommand(order.id()), userWithPermission());

    assertThat(result.status()).isEqualTo(ReviewStatus.SUBMITTED_PENDING_NOTIFICATION);
    assertThat(orderRepository.get(order.id()).status()).isEqualTo(ReviewStatus.SUBMITTED_PENDING_NOTIFICATION);
}
```

## [01-配置管理](../standards/01-基础编码规范/06-配置依赖环境与构建规范/01-配置管理.md)

### 二、典型使用示例

```java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.context.properties.bind.ConstructorBinding;
import org.springframework.context.annotation.Configuration;

@ConfigurationProperties(prefix = "app.device-service")
public final class DeviceServiceProperties {
    /** 连接超时，必须为正数。 */
    private final Duration connectTimeout;
    /** 读取超时，不小于连接超时。 */
    private final Duration readTimeout;

    @ConstructorBinding
    public DeviceServiceProperties(Duration connectTimeout, Duration readTimeout) {
        if (connectTimeout == null || readTimeout == null
                || connectTimeout.isNegative() || connectTimeout.isZero()
                || readTimeout.compareTo(connectTimeout) < 0) {
            throw new IllegalArgumentException("设备服务超时配置无效");
        }
        this.connectTimeout = connectTimeout;
        this.readTimeout = readTimeout;
    }

    public Duration getConnectTimeout() { return connectTimeout; }
    public Duration getReadTimeout() { return readTimeout; }
}

@Configuration
@EnableConfigurationProperties(DeviceServiceProperties.class)
class DeviceServiceConfiguration {
}
```
