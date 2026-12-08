# Complaint routing evaluation

The corpus contains 108 synthetic English reports in nine classes. Each class has 12 examples. No real citizen reports or translated examples were evaluated.

Stratified split: 63 training, 18 validation, 27 test. The original test split uses seed 42. Validation uses seed 17 on the remaining rows. Normalized duplicates and unknown labels fail validation. TF-IDF vocabularies and logistic regressions fit only the training partition. The word and character candidates were compared on validation macro F1.

Validation macro F1: word 0.556, character 0.593.
Selected character features. Test accuracy 0.444.

```text
                              precision    recall  f1-score   support

                    Drainage      0.200     0.333     0.250         3
Electricity and streetlights      0.500     0.333     0.400         3
      Garbage and sanitation      0.000     0.000     0.000         3
        Other civic problems      1.000     0.667     0.800         3
                   Pollution      0.667     0.667     0.667         3
       Public infrastructure      0.250     0.333     0.286         3
          Roads and potholes      0.500     0.333     0.400         3
                     Traffic      1.000     0.667     0.800         3
                Water supply      0.500     0.667     0.571         3

                    accuracy                          0.444        27
                   macro avg      0.513     0.444     0.464        27
                weighted avg      0.513     0.444     0.464        27
```

Confusion matrix in the class order above. Rows are actual classes and columns are predictions.

```text
[[1 0 1 0 0 0 0 0 1]
 [0 1 0 0 0 1 0 0 1]
 [1 0 0 0 1 1 0 0 0]
 [0 0 1 2 0 0 0 0 0]
 [0 1 0 0 2 0 0 0 0]
 [1 0 0 0 0 1 1 0 0]
 [1 0 0 0 0 1 1 0 0]
 [1 0 0 0 0 0 0 2 0]
 [0 0 1 0 0 0 0 0 2]]
```

The original published test partition has been inspected before. Three test examples per class give coarse recall estimates. These results measure the model alone on synthetic data. Production performance, urgency and multilingual routing require independently labelled field data.

The API preserves citizen selections. An uncalibrated model score below 0.65 falls back to an explicit English, Hindi or Marathi keyword match. Ties or absent matches enter general review. No probability is assigned to a keyword match. Suggestions retain their source, version and original-text excerpt. Staff can record a correction.

Reproduce with `python ml/training/train_classifier.py` using the pinned scikit-learn version.
