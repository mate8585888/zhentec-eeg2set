classdef TestBatchZhenTecNT1Channels < matlab.unittest.TestCase
    methods (Test)
        function overwritesValidSetInNestedFolder(testCase)
            rootFolder = tempname;
            nestedFolder = fullfile(rootFolder, 'subject01');
            mkdir(nestedFolder);
            cleanup = onCleanup(@() rmdir(rootFolder, 's')); %#ok<NASGU>

            EEG = TestBatchZhenTecNT1Channels.makeDataset(34);
            EEG.data(34, :) = 0;
            expectedData = EEG.data(1:30, :);
            EEG = pop_saveset( ...
                EEG, ...
                'filename', 'subject01_convert.set', ...
                'filepath', nestedFolder, ...
                'savemode', 'onefile');

            summary = batch_zhentec_nt1_channels(rootFolder);

            testCase.verifyEqual(summary.total, 1);
            testCase.verifyEqual(summary.success, 1);
            testCase.verifyEqual(summary.failed, 0);

            processed = pop_loadset( ...
                'filename', 'subject01_convert.set', ...
                'filepath', nestedFolder);
            testCase.verifyEqual(processed.nbchan, 30);
            testCase.verifyEqual(processed.chanlocs(1).labels, 'Fp1');
            testCase.verifyEqual({processed.chanlocs(28:30).labels}, {'Oz', 'O1', 'O2'});
            testCase.verifyEqual(processed.data, expectedData);
        end

        function reportsInvalidFileAndProcessesRemainingFiles(testCase)
            rootFolder = tempname;
            mkdir(rootFolder);
            cleanup = onCleanup(@() rmdir(rootFolder, 's')); %#ok<NASGU>

            invalid = TestBatchZhenTecNT1Channels.makeDataset(34);
            invalid = pop_saveset( ...
                invalid, ...
                'filename', 'a_invalid_convert.set', ...
                'filepath', rootFolder, ...
                'savemode', 'onefile');

            valid = TestBatchZhenTecNT1Channels.makeDataset(34);
            valid.data(34, :) = 0;
            valid = pop_saveset( ...
                valid, ...
                'filename', 'b_valid_convert.set', ...
                'filepath', rootFolder, ...
                'savemode', 'onefile');

            summary = batch_zhentec_nt1_channels(rootFolder);

            testCase.verifyEqual(summary.total, 2);
            testCase.verifyEqual(summary.success, 1);
            testCase.verifyEqual(summary.failed, 1);

            unchanged = pop_loadset( ...
                'filename', 'a_invalid_convert.set', ...
                'filepath', rootFolder);
            testCase.verifyEqual(unchanged.nbchan, 34);
            testCase.verifyEqual(unchanged.chanlocs(1).labels, 'EEG001');

            processed = pop_loadset( ...
                'filename', 'b_valid_convert.set', ...
                'filepath', rootFolder);
            testCase.verifyEqual(processed.nbchan, 30);
            testCase.verifyEqual(processed.chanlocs(30).labels, 'O2');
        end
    end

    methods (Static, Access = private)
        function EEG = makeDataset(channelCount)
            EEG = eeg_emptyset;
            EEG.data = reshape(single(1:(channelCount * 20)), channelCount, 20);
            EEG.nbchan = channelCount;
            EEG.pnts = 20;
            EEG.trials = 1;
            EEG.srate = 500;
            EEG.xmin = 0;
            EEG.xmax = (EEG.pnts - 1) / EEG.srate;
            EEG.setname = 'batch-test';
            for channelIndex = 1:channelCount
                EEG.chanlocs(channelIndex).labels = sprintf('EEG%03d', channelIndex);
            end
            EEG = eeg_checkset(EEG);
        end
    end
end
