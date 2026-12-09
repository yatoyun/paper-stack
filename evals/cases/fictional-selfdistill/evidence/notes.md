# Experiment notes (fictional)

## Data

- NoisyFood-20: 20 classes. 40% symmetric label noise injected into the training set. The test set has clean labels. We did not make a validation split.
- WebBirds-50: 50 classes with labels scraped from the web. Our noise estimate is 25-35% from a hand check of 200 images; the estimate is rough.

## Models and training

- Backbone: ResNet-34. Trained from scratch on NoisyFood-20; ImageNet-pretrained on WebBirds-50.
- Teacher: cross-entropy on the noisy labels, 120 epochs.
- Generations: G(k+1) trains on the soft labels of G(k), same architecture, 120 epochs each.
- Temperature: G1 used a fixed temperature of 2. G2 and G3 anneal the temperature from 4 to 1. We have no run of G2 or G3 without annealing.
- Language prior (LP): class names embedded with a frozen text encoder. Soft labels are mixed with the text-similarity distribution with weight lambda. We tried lambda in {0.1, 0.3, 0.5} and kept 0.3 because it gave the best test accuracy. Only one text encoder was tried.

## Model selection

- NoisyFood-20: for Teacher, G1-G3 and every LP run, we kept the checkpoint with the best test accuracy, because there was no validation split and time was short.
- Baselines: last epoch.

## Baselines

- Baseline-A (sample selection) and Baseline-B (label correction): official code with the default hyperparameters from their papers. Not tuned on NoisyFood-20.
- Baselines were run on NoisyFood-20 only.

## Runs

- 5 seeds (1-5) for every configuration in results.csv.
- One A100 GPU per run, about 3 hours per generation on NoisyFood-20.
