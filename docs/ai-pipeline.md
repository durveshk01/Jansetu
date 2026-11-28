# Complaint classification baseline

All examples are synthetic English-language reports. Accuracy on this small corpus does not measure performance on real complaints or other languages.

scikit-learn 1.9.0. Stratified holdout with seed 42. Training rows 81, test rows 27. The bundled model was fit only on the training rows.

Holdout accuracy 0.407

```text
                              precision    recall  f1-score   support

                    Drainage      0.500     0.333     0.400         3
Electricity and streetlights      0.000     0.000     0.000         3
      Garbage and sanitation      0.000     0.000     0.000         3
        Other civic problems      0.750     1.000     0.857         3
                   Pollution      0.500     0.667     0.571         3
       Public infrastructure      0.167     0.333     0.222         3
          Roads and potholes      0.667     0.667     0.667         3
                     Traffic      0.000     0.000     0.000         3
                Water supply      0.500     0.667     0.571         3

                    accuracy                          0.407        27
                   macro avg      0.343     0.407     0.365        27
                weighted avg      0.343     0.407     0.365        27
```

Confusion matrix in the class order above. Rows are actual classes and columns are predictions.

```text
[[1 0 1 0 0 0 0 0 1]
 [0 0 0 0 0 2 0 0 1]
 [0 0 0 0 1 1 0 1 0]
 [0 0 0 3 0 0 0 0 0]
 [0 0 0 1 2 0 0 0 0]
 [0 0 0 0 0 1 1 1 0]
 [0 0 0 0 0 1 2 0 0]
 [1 0 0 0 1 1 0 0 0]
 [0 0 1 0 0 0 0 0 2]]
```

Reproduce with `python ml/training/train_classifier.py` from the repository root.
