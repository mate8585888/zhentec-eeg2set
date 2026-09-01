function summary = batch_zhentec_nt1_channels(rootFolder)
%BATCH_ZHENTEC_NT1_CHANNELS 原位覆盖并整理 *_convert.set 的 NT1 通道。

rootFolder = char(rootFolder);
files = dir(fullfile(rootFolder, '**', '*_convert.set'));
summary = struct('total', numel(files), 'success', 0, 'failed', 0);

fprintf('在以下目录找到 %d 个 *_convert.set 文件：%s\n', summary.total, rootFolder);

for fileIndex = 1:summary.total
    file = files(fileIndex);
    fprintf('[%d/%d] 正在处理：%s\n', fileIndex, summary.total, ...
        fullfile(file.folder, file.name));

    try
        EEG = pop_loadset('filename', file.name, 'filepath', file.folder);
        EEG = zhentec_nt1_apply_channels(EEG);
        EEG = pop_saveset( ...
            EEG, ...
            'filename', file.name, ...
            'filepath', file.folder, ...
            'savemode', 'onefile');

        summary.success = summary.success + 1;
        fprintf('     已覆盖保存：30个头皮 EEG 通道，Fp1 至 O2。\n');
    catch exception
        summary.failed = summary.failed + 1;
        fprintf(2, '     失败，文件未改动：%s [%s]\n', ...
            exception.message, exception.identifier);
    end
end

fprintf('完成：成功 %d/%d 个，失败 %d 个。\n', ...
    summary.success, summary.total, summary.failed);
end
