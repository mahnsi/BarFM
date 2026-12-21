//top 10 arrists
//if month is selected, one set a day - past 30 days or can select a specific month
//if year is selected, show data by month (one set per month)
//all time- by month and year (one set a month)
//for custom, just have a year selection or month of the year selection

let chartTitle = '';

document.addEventListener('DOMContentLoaded', function() {
  const formContainer = document.getElementById('form_container');
  const getBackButton = document.getElementById('again_button');
  const outputContainer = document.getElementById('output_container');
  chartTitle = document.getElementById('heading');
  const myForm = document.getElementById('start_form');

  const formMessage = document.getElementById('form_message');
  const yearSelect = document.getElementById('year_select');

  //fill the year dropdown, newest first (last.fm started in 2002)
  for (let y = new Date().getFullYear(); y >= 2002; y--) {
    yearSelect.add(new Option(y, y));
  }
  //picking a year also selects the year radio button
  yearSelect.addEventListener('change', () => document.getElementById('year').checked = true);

  //if the form is visible, then the back to form button is not visible
  if (formContainer.style.display != 'none') {
    outputContainer.style.display ='none';
  } 

  // Triggered when form is submitted 
  function toggleForm() {
    if (formContainer.style.display === 'none') {
      formContainer.style.display = 'block';
      outputContainer.style.display ='none';
      
    } else {
      //submit has been pressed and the form is visible. make form invisible.
      formContainer.style.display = 'none';
      outputContainer.style.display ='block';
    }
  }

  // Event listener for form submission
  myForm.addEventListener('submit', function(event) {
    event.preventDefault(); // Prevent default form submission behavior
    event.stopPropagation(); 
    const username = document.getElementById('username').value.trim();
    const checked = document.querySelector('input[name="time_frame"]:checked');
    if (!username || !checked) {
      formMessage.textContent = !username ? "Enter a username." : "Pick a time frame.";
      return;
    }
    formMessage.textContent = "";
    const frame = checked.value;
    const year = Number(yearSelect.value); // only used when frame is "year"
    console.log("1. Entered user: ", username);
    console.log("2. Entered Time Frame: ", frame);
    toggleForm(); 
    myForm.reset(); // Clear form fields

    //get data set from form submission
    getDataSet(username, frame, year).catch(err => {
      console.error("Fatal error in getDataSet:", err);
      // prevent refresh on error
      chartTitle.textContent = err.userMessage || "Something went wrong. Try again.";
    });

  });

  // Event listener for redo click to toggle form visibility
  getBackButton.addEventListener('click', toggleForm);
});

//an error with a message that can be shown on the page
function userError(message) {
  const err = new Error(message);
  err.userMessage = message;
  return err;
}

function getEpoch(username) {
  return new Promise((resolve, reject) => {
      const currentDate = new Date();
      const unixTime_s = (currentDate.getTime()) / 1000;
      const URL = "http://localhost:5001/lastfm?method=user.getinfo&user=" + username;

      fetch(URL)
          .then(response => {
              if (!response.ok) {
                if (response.status === 404){
                  chartTitle.textContent = 'User not found.';
                  throw userError('User not found.');
                }
                else{
                  throw new Error('Network error');
                }
            }
            else{
              chartTitle.textContent = 'Chart for user ' + username;
            }
              return response.json();
          })
          .then(data => {
              const user = data.user;
              const epoch = Number(user.registered.unixtime); // comes as a string
              const date = new Date(epoch * 1000); // convert seconds to milliseconds
              console.log("4: Account created: " + date + epoch);
              resolve(epoch); 
          })
          .catch(error => {
              console.error('Operation error', error);
              reject(error);
          });
  });
}


async function getDataSet(username, period, year) {
  console.log("3: getting data set for user " + username);
      const epoch = await getEpoch(username); // Wait for getEpoch to finish- returns epoch in seconds
      const artists_array = []; const plays_array = []; const all_artists = new Map();
      let from = 0; let to = 0; let interval = 0;
      to = Math.floor(Date.now() / 1000);//current unix time in seconds
      //check timeframe
      if (period === "lmonth") {
        from = to - (2592000); //from is one month before "now (to)". 1 month = 2592000 seconds
        interval = 172800;  //for 1 month we want the interval to be every 2 days.. seconds in 2 days: 172800
      }
      else if (period === "lyear"){
        from = to - 31536000;
        interval = 2592000; //for 1 year we want the interval to be every month.. seconds in 30 days: 2592000
      }

      else if (period === "alltime"){
        from = epoch;
        interval = 2592000; //for all time we want the interval to be every month.. seconds in 30 days: 2592000
      }

      else if (period === "year"){
        from = new Date(year, 0, 1).getTime() / 1000;
        to = Math.min(to, new Date(year + 1, 0, 1).getTime() / 1000);
        interval = 2592000;
      }

      if(from<epoch){
        console.log("account created after timeframe start");
        from = epoch;
      }
      if(from>=to){
        throw userError("This account has no scrobbles in that time frame.");
      }
      console.log("data from: " + from + " to: " + to);

      //end date of each period. monthly intervals end on the 1st of the next month so the labels are real months
      const monthly = interval === 2592000;
      const period_ends = [];
      let end = from;
      while (end < to) {
        const d = new Date(end * 1000);
        end = monthly ? new Date(d.getFullYear(), d.getMonth() + 1, 1).getTime() / 1000 : end + interval;
        period_ends.push(Math.min(end, to));
      }
      const label_format = monthly ? {month: "short", year: "numeric"} : {month: "short", day: "numeric", year: "numeric"};

  try{
   let j=0;
   let k = 0;
   let timestamp_array = [];
   const top_artists = new Set(); //artists that reach the top 10 in at least one period
      for (const i of period_ends){
        //changes 'to' and from=i values based on iteration
        const URL = "http://localhost:5001/lastfm?method=user.getweeklyartistchart&user=" +
          username 
          +"&from="+ from
          +"&to="+ i
          + "&format=json";

        const response = await fetch(URL);

        if (!response.ok) {
          throw new Error('Network error');
        }
        const data = await response.json();
        
        //get data from retrieved json object
        const chart = data.weeklyartistchart;
        const artists = [].concat(chart.artist || []); //a single artist comes as an object, not an array

        for (const artist of artists) {
          if(j<10){//read top 10 (for each date) only
            artists_array.push(artist.name); //for logging purposes
            plays_array.push(artist.playcount); //for logging purposes

            top_artists.add(artist.name);

            if (!all_artists.has(artist.name)) {
              all_artists.set(artist.name, new Array(period_ends.length).fill(0)); //lists of all unique artists that show up in the top 10 in the whole time period
            }
            
            const arr = all_artists.get(artist.name)
            arr[k] = Number(artist.playcount); // add the playcount for that artist at index k (time period k)

            j++;
          }
          else {
            //outside the top 10: still save the count so bars don't drop to 0
            if (!all_artists.has(artist.name)) all_artists.set(artist.name, new Array(period_ends.length).fill(0));
            all_artists.get(artist.name)[k] = Number(artist.playcount);
          }
        }

        //have all the unique artists in one column (all_artists)
        //for each iteration, append a new column with the plays of each artist for that period
        //column headers will be: first column = "artists", next colums are the date range
        //for an artist thats not in the top 10 for that period, put a 0 in the plays column

        console.log("data for period: " + new Date(from * 1000) + " to: " + new Date(i * 1000));
        console.log(artists_array);
        console.log(plays_array);

        //clear arrays for next iteration
        artists_array.length = 0;
        plays_array.length = 0;
        j=0;

        timestamp_array.push(new Date((i - 1) * 1000).toLocaleDateString("en-US", label_format)); //push the date of the period to the timestamp array

        k++;
      
      }
      console.log("all unique artists with plays: ", all_artists);
      console.log("timestamp array: ", timestamp_array);

      if (top_artists.size === 0) {
        throw userError("This account has no scrobbles in that time frame.");
      }

      //only send artists that were in the top 10 at some point
      const obj = Object.fromEntries([...all_artists].filter(([name]) => top_artists.has(name)));
      const hi = JSON.stringify({labels: timestamp_array, artists: obj});
      fetch("http://localhost:5001/save_data", { //fetch (send http request) to the flask python server
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: hi
    })
    .then(res => res.json())
    .then(data => {
      chartTitle.textContent = "Generating animation...";
      pollForAnimation(); // start polling 
      //console.log("Data sent to Python:", data)
      //return data;
    })
    .catch(err => {
      console.error("Error sending to Python:", err);
      chartTitle.textContent = "Something went wrong. Try again.";
    });

    function pollForAnimation() {
      const pollStart = Date.now();
      const pollInterval = setInterval(() => {
        if (Date.now() - pollStart > 5 * 60 * 1000) { //give up after 5 minutes
          clearInterval(pollInterval);
          chartTitle.textContent = "The animation is taking too long. Try again.";
          return;
        }
        fetch("http://localhost:5001/render_status")
          .then(res => res.json())
          .then(result => {
            if (result.status === "success") {
              clearInterval(pollInterval);
              const video = document.getElementById("animation");
              video.src = "http://localhost:5001/animation?" + new Date().getTime(); // timestamp to prevent caching
              video.load();
              video.play();
              chartTitle.textContent = "";
            } else if (result.status === "error") {
              clearInterval(pollInterval);
              chartTitle.textContent = "Error generating animation.";
            }
            // if "rendering", just keep polling
          })
          .catch(err => {
            clearInterval(pollInterval);
            console.error("Poll error:", err);
            chartTitle.textContent = "Something went wrong. Try again.";
          });
      }, 3000); // check every 3 seconds
    }
      
  } catch (error) {
      console.error('Operation herror..', error);
      throw error; // let the form handler show a message
  }
}