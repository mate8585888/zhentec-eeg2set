function EEG = zhentec_nt1_apply_channels(EEG)
%ZHENTEC_NT1_APPLY_CHANNELS 应用已确认的臻泰 NT1 通道结构。

labels = { ...
    'Fp1', 'Fp2', 'Fz', 'F3', 'F4', 'F7', 'F8', ...
    'FCz', 'FC3', 'FC4', 'FT7', 'FT8', ...
    'Cz', 'C3', 'C4', 'T3', 'T4', ...
    'CPz', 'CP3', 'CP4', 'TP7', 'TP8', ...
    'Pz', 'P3', 'P4', 'T5', 'T6', ...
    'O1', 'Oz', 'O2'};

isOriginal34 = EEG.nbchan == 34 && size(EEG.data, 1) == 34;
isLegacy33 = EEG.nbchan == 33 && size(EEG.data, 1) == 33 && ...
    numel(EEG.chanlocs) >= 33 && ...
    isequal({EEG.chanlocs(31:33).labels}, {'HEOL', 'HEOR', 'Trig'});

if ~isOriginal34 && ~isLegacy33
    error( ...
        'eeg2set:ZhenTecNT1:Expected34Channels', ...
        '需要原始34通道数据或旧版33通道结果，当前数据未做修改。');
end

if isOriginal34
    channel34 = double(EEG.data(34, :, :));
    if any(channel34(:) ~= 0)
        error( ...
            'eeg2set:ZhenTecNT1:Channel34NotZero', ...
            '第34通道不是全零，未做修改。');
    end
    channelsToRemove = [31 32 33 34];
else
    channelsToRemove = [31 32 33];
end

EEG = pop_select(EEG, 'nochannel', channelsToRemove);

for channelIndex = 1:numel(labels)
    EEG.chanlocs(channelIndex).labels = labels{channelIndex};
    EEG.chanlocs(channelIndex).type = 'EEG';
end

EEG = eeg_checkset(EEG);
end
