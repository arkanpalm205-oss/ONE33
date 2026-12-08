# Inputs for the 3D generator
One folder per room. Put one or more photos of that room inside (jpg, png or webp).
- 1 photo: the generator builds the room from that single view.
- 2 to 4 photos: they are treated as views spread evenly around the room. For exact directions, add `prompt.json`, for example
  `{"azimuths":[0,90,180],"text":"modern apartment living room","model":"marble-1.1-plus"}`
  (0 = front, 90 = right, 180 = back, 270 = left, in file-name order).
Results appear in `outputs/<room>/`.
