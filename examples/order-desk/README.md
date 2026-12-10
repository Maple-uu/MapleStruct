# 示例：Harbor Supply 采购台（合成数据，本机练习用）

这是一个小型本机应用，用来演示“设计落地到代码”（Design-to-Code）：把批准的设计安全地应用到一个已有的应用上，先给计划、再预览、批准后才应用，并且可以回滚。

运行：

```
python examples/order-desk/app.py --database <临时文件.sqlite>
```

然后打开 `http://127.0.0.1:8080`。

- 示例账户（**全部虚构**，只在本机 127.0.0.1 上练习用）：采购员 `buyer / desk-buy`，只读查看者 `reader / desk-view`。
- 第一次运行时，会生成 12 张虚构的订单。

业务测试：

```
python -m unittest discover -s examples/order-desk -v
```

还原某个已交付的示例案例（只针对这个合成示例）：

```
python scripts/maplestruct.py design integrate restore-fixture B
```

（也可以是 A、C。）命令会先检查交付清单和当前文件的摘要，再恢复那一个样式表。对其他目标，请用 `integrate rollback WORK`，并指定原来的审阅目录。
