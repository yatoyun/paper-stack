# Experiment notes (fictional)

## Question

Can a segmentation model trained only on labeled daytime images do better at night when its training images are made to look like night? We have pixel labels for training only on DayDrive.

## Data

- DayDrive: 3,000 daytime images, 19 classes. Train/val/test 2,400/200/400. Every model trains on the 2,400 training images and nothing else.
- NightDrive: 1,200 night-time images from one city, same classes. Labels exist only for its 100 validation and 300 test images; its 800 training images are unlabeled and were not used.
- DuskCity: 300 images taken at dusk, same classes, with labels. Val/test 100/200. Used for testing only.

## Model and training

- Encoder: ResNet-50 (He et al., CVPR 2016), pretrained on ImageNet. Decoder: two convolution layers and bilinear upsampling.
- 80 epochs, SGD with momentum 0.9, learning rate 0.01 with polynomial decay, batch size 8, 512 × 1024 crops. The same for every configuration.
- Checkpoint: the last epoch, for every configuration.
- 5 seeds (1 to 5) for every configuration in results.csv. Runs with the same seed share the initialization of the decoder and the order of the training data, so runs pair by seed across configurations.
- One GPU per run, about 2 hours.

## Augmentations

- Low-light augmentation (LLA), applied to each training image with probability 0.5. Two parts:
  - gamma darkening: each pixel's brightness x in [0, 1] becomes x^gamma, with gamma drawn uniformly from [2, 4];
  - sensor noise: Poisson-Gaussian noise, a signal-dependent part plus a constant read-noise part, with levels drawn per image.
- Why these two parts: night images are darker than day images, and their sensor noise is large relative to the signal. We designed LLA to imitate these two differences. We did not measure how closely the augmented images match NightDrive.
- LLA-gamma and LLA-noise: one part alone, with the same probability.
- Photometric jitter (Jitter): brightness, contrast and saturation each scaled by a factor in [0.6, 1.4], with probability 0.5.
- Tuning: the gamma range and the noise levels of LLA, and the range of Jitter, were each chosen with 10 trials on the NightDrive validation split. Same budget for both.
- The augmentations act only during training. Inference time does not change.

## Reporting

- mIoU on the test splits: mean ± sample standard deviation over the 5 seeds.
- Differences between configurations: mean of the paired per-seed differences, with its 95% confidence interval (Student's t, 4 degrees of freedom).

## Known limits

- NightDrive comes from one city.
- One encoder (ResNet-50).
- The noise model is not calibrated to any particular camera.
- No night-time labels were used for training, so we did not compare with a model trained on night labels.
