classdef TestZhenTecNT1Channels < matlab.unittest.TestCase
    methods (Test)
        function appliesConfirmedLayoutWithoutChangingSignalData(testCase)
            EEG = TestZhenTecNT1Channels.makeDataset(34);
            EEG.data(34, :) = 0;
            expectedData = EEG.data(1:30, :);
            expectedLabels = { ...
                'Fp1', 'Fp2', 'Fz', 'F3', 'F4', 'F7', 'F8', ...
                'FCz', 'FC3', 'FC4', 'FT7', 'FT8', ...
                'Cz', 'C3', 'C4', 'T3', 'T4', ...
                'CPz', 'CP3', 'CP4', 'TP7', 'TP8', ...
                'Pz', 'P3', 'P4', 'T5', 'T6', ...
                'Oz', 'O1', 'O2'};

            EEG = zhentec_nt1_apply_channels(EEG);

            testCase.verifyEqual(EEG.nbchan, 30);
            testCase.verifyEqual(EEG.data, expectedData);
            testCase.verifyEqual({EEG.chanlocs.labels}, expectedLabels);
            testCase.verifyTrue(all(strcmp({EEG.chanlocs.type}, 'EEG')));
        end

        function rejectsNonzeroChannel34(testCase)
            EEG = TestZhenTecNT1Channels.makeDataset(34);

            testCase.verifyError( ...
                @() zhentec_nt1_apply_channels(EEG), ...
                'eeg2set:ZhenTecNT1:Channel34NotZero');
        end

        function convertsLegacy33ChannelOutputTo30Channels(testCase)
            EEG = TestZhenTecNT1Channels.makeDataset(33);
            EEG.chanlocs(31).labels = 'HEOL';
            EEG.chanlocs(32).labels = 'HEOR';
            EEG.chanlocs(33).labels = 'Trig';
            expectedData = EEG.data(1:30, :);

            EEG = zhentec_nt1_apply_channels(EEG);

            testCase.verifyEqual(EEG.nbchan, 30);
            testCase.verifyEqual(EEG.data, expectedData);
            testCase.verifyEqual({EEG.chanlocs(28:30).labels}, {'Oz', 'O1', 'O2'});
            testCase.verifyTrue(all(strcmp({EEG.chanlocs.type}, 'EEG')));
        end

        function rejectsUnexpectedChannelCount(testCase)
            EEG = TestZhenTecNT1Channels.makeDataset(33);

            testCase.verifyError( ...
                @() zhentec_nt1_apply_channels(EEG), ...
                'eeg2set:ZhenTecNT1:Expected34Channels');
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
            for channelIndex = 1:channelCount
                EEG.chanlocs(channelIndex).labels = sprintf('EEG%03d', channelIndex);
            end
            EEG = eeg_checkset(EEG);
        end
    end
end
