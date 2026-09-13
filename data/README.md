This is the data folder that contains all data that is used specifically for the training.
Contains clean and complete versions of the data from the ./dataset directory.

Size: 2,313,811 rows (one per player per week), 23,754 players, no missing values.
Label: injury means a new injury starts that week, the 7-day label we gave the professor. It's 1 in 1.8% of weeks. There are also 2-week and 4-week versions.

Rest of the data cleanup and preparation is logged in the notebook chapter 3

Removed n/a values that cant be filled in
Completed n/a params that can be calculated using mean values
Joined tables 
Did more advanced things that are logged in the MainNotebook.ipynb
