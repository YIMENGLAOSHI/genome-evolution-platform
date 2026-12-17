# 上游工具接入策略

默认不将上游工具源码直接打入本仓库。原因：上游许可证、依赖、版本和子模块需要逐仓审查；盲目复制会造成许可证与供应链风险。

建议 P0 依次接入 OrthoFinder、IQ-TREE 3、FastOMA、eggNOG-mapper；P1 再接 HGTector、SNaQ.jl、HyDe、PGGB 和 SynBioHub。每次接入保存 tag/commit、LICENSE 版本、容器 digest、运行参数及输入文件 hash。脚本会留下 `.COMMIT` 文件，但不会自动批准再分发。

在 Windows 下，可逐个使用 `git clone --filter=blob:none --depth 1 URL PATH`，并用 `git rev-parse HEAD` 锁定提交。
